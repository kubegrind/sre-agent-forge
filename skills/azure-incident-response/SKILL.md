---
name: azure-incident-response
description: Investigate a live Azure incident across services using Resource Health, Azure Monitor metrics and logs, the activity log and deployment history, and turn the evidence into a cause, a mitigation proposal and an incident report. Use when something in Azure is down or degraded, the user asks "what changed" in Azure, an Azure Monitor alert fired, or an Azure incident timeline is needed.
---

# Azure Incident Response

Find what changed and where the fault started in Azure. incident-response owns the overall incident and the postmortem.

## When to Use
- An Azure service or alert needs cross-service investigation
- The user asks what changed in Azure before a failure
- A timeline or root cause needs Azure evidence

## When Not to Use
- One service with a known symptom, use Microsoft's azure-diagnostics
- An AKS workload or node, use Microsoft's aks-troubleshooting or kubernetes-troubleshooting
- AWS evidence, use aws-incident-response
- Severity, communication and the postmortem, use incident-response
- An access failure traced to roles or identity, use azure-rbac-review

## Steps

Custom guidance. The tools belong to Microsoft's Azure MCP Server; those starting with `arm_` need the `azure-arm` server.

1. **Alert.** Record the alert rule, resource ID, start time in UTC and user impact. The `azure` server has no alert tool: list fired alerts with the `alerts-fired` query through `arm_execute_query`, read alert events in `monitor_activitylog_list`, or ask for them.

2. **Identify the resource.** Resolve subscription, resource group and type with `group_resource_list`, or `arm_execute_query` across groups. Confirm the subscription with the user if more than one matches.

3. **Check Azure first.** `resourcehealth_availability-status_get` for the resource and `resourcehealth_health-events_list` for platform incidents and maintenance. A platform incident changes the plan: mitigate around it.

4. **Inspect metrics.** List names with `monitor_metrics_definitions`, then `monitor_metrics_query` over the incident window and the same window a day earlier.

5. **Query logs.** Find the workspace and its tables with `monitor_workspace_list` and `monitor_table_list`, then use `monitor_resource_log_query` or `monitor_workspace_log_query` with the [queries](#queries). Always bound the time range and row count, and project only needed columns.

   **Traces**: take `OperationId` of a failed request, and run `one-operation`.

6. **Inspect recent changes.** `monitor_activitylog_list` for writes, deletes and role changes, and `arm_get_deployment_status` for deployments. Where pipelines deploy, compare with the Azure DevOps runs.

7. **Check dependencies.** Repeat steps 3 to 5 for what the resource calls: identity, Key Vault, database, DNS, private endpoints, downstream APIs.

8. **Determine the cause.** State trigger, mechanism and symptom, each with its evidence. Call it a hypothesis when one is missing. Give the confidence, and list what was not measured, denied or empty.

9. **Recommend mitigation.** Give the exact command or portal action, its risk and its rollback. Do not run it.

10. **Verify recovery.** After a human acts, rerun the metrics and logs that showed the fault. Use Microsoft's verify-observability-fix for agreed thresholds.

11. **Report.** Hand the UTC timeline and cause to incident-response.

## Queries

Set the time range in the tool as well. Adapt table and column names to what `monitor_table_list` shows: classic Application Insights resources use `requests`, `dependencies` and `exceptions`.

```kusto
// failed-requests
AppRequests
| where TimeGenerated > ago(1h)
| where Success == false
| summarize Failures = count() by bin(TimeGenerated, 5m), Name, ResultCode
| order by TimeGenerated asc
| take 500

// request-latency
AppRequests
| where TimeGenerated > ago(1h)
| summarize Requests = count(), P50 = percentile(DurationMs, 50), P95 = percentile(DurationMs, 95) by bin(TimeGenerated, 5m), Name
| order by TimeGenerated asc
| take 500

// failure-ratio-by-version
AppRequests
| where TimeGenerated > ago(1h)
| summarize Requests = count(), Failures = countif(Success == false) by AppVersion
| extend Ratio = todouble(Failures) / Requests
| order by Ratio desc
| take 50

// failed-dependencies
AppDependencies
| where TimeGenerated > ago(1h)
| summarize Calls = count(), Failures = countif(Success == false), P95 = percentile(DurationMs, 95) by Target, DependencyType
| where Failures > 0
| order by Failures desc
| take 50

// top-exceptions
AppExceptions
| where TimeGenerated > ago(1h)
| summarize Count = count(), First = min(TimeGenerated), Last = max(TimeGenerated) by ExceptionType, ProblemId
| order by Count desc
| take 50

// one-operation
union AppRequests, AppDependencies, AppExceptions
| where TimeGenerated > ago(1h)
| where OperationId == "OPERATION_ID"
| project TimeGenerated, Type, Name, Target, Success, DurationMs, ExceptionType
| order by TimeGenerated asc
| take 200

// control-plane-changes
AzureActivity
| where TimeGenerated > ago(24h)
| where ActivityStatusValue == "Success"
| where OperationNameValue has_any ("write", "delete", "action")
| project TimeGenerated, OperationNameValue, ResourceGroup, _ResourceId
| order by TimeGenerated desc
| take 100

// aks-pod-problems
KubePodInventory
| where TimeGenerated > ago(1h)
| where PodStatus != "Running" or PodRestartCount > 0
| summarize Restarts = max(PodRestartCount), Status = arg_max(TimeGenerated, PodStatus) by Namespace, Name
| order by Restarts desc
| take 50

// aks-container-errors
ContainerLogV2
| where TimeGenerated > ago(1h)
| where LogLevel in ("error", "critical")
| summarize Errors = count() by bin(TimeGenerated, 5m), PodNamespace, ContainerName
| order by TimeGenerated asc
| take 500

// ingestion-check
union withsource = TableName AppRequests, AppDependencies, AppExceptions
| where TimeGenerated > ago(1h)
| summarize Rows = count(), Last = max(TimeGenerated) by TableName
| take 20

// alerts-fired
alertsmanagementresources
| where type =~ "microsoft.alertsmanagement/alerts"
| where properties.essentials.monitorCondition == "Fired"
| project name, severity = properties.essentials.severity, start = properties.essentials.startDateTime, target = properties.essentials.targetResource
| take 50
```

`alerts-fired` runs in Resource Graph, the others in Log Analytics.

## Reference Material
- [Azure Resource Health](https://learn.microsoft.com/azure/service-health/resource-health-overview), [activity log](https://learn.microsoft.com/azure/azure-monitor/platform/activity-log), [KQL](https://learn.microsoft.com/kusto/query/)
- Microsoft's azure-monitor skill for what a signal, alert type or agent means
- `docs/azure.md` for setup and permissions

## Notes
- The activity log covers the control plane. Data-plane changes need resource logs, which are off until diagnostic settings enable them.
- Empty results can mean no access or no diagnostic setting. Say which one you checked.
- Log ingestion lags by minutes, so recent silence is not recovery.
