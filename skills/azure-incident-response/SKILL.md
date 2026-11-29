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

1. **Alert.** Record the alert rule, resource ID, start time in UTC and user impact.

2. **Identify the resource.** Resolve subscription, resource group and type with `group_resource_list`, or `arm_execute_query` across groups. Confirm the subscription with the user if more than one matches.

3. **Check Azure first.** `resourcehealth_availability-status_get` for the resource and `resourcehealth_health-events_list` for platform incidents and maintenance. A platform incident changes the plan: mitigate around it.

4. **Inspect metrics.** List names with `monitor_metrics_definitions`, then `monitor_metrics_query` over the incident window and the same window a day earlier.

5. **Query logs.** `monitor_resource_log_query` or `monitor_workspace_log_query`. Always bound the time range and row count, and project only needed columns:
   ```kusto
   AppRequests
   | where TimeGenerated between (datetime(<start>) .. datetime(<end>))
   | where Success == false
   | summarize failures = count() by bin(TimeGenerated, 5m), Name, ResultCode
   | order by TimeGenerated asc
   ```

6. **Inspect recent changes.** `monitor_activitylog_list` for writes, deletes and role changes, and `arm_get_deployment_status` for deployments. Where pipelines deploy, compare with the Azure DevOps runs.

7. **Check dependencies.** Repeat steps 3 to 5 for what the resource calls: identity, Key Vault, database, DNS, private endpoints, downstream APIs.

8. **Determine the cause.** State trigger, mechanism and symptom, each with its evidence. Call it a hypothesis when one is missing.

9. **Recommend mitigation.** Give the exact command or portal action, its risk and its rollback. Do not run it.

10. **Verify recovery.** After a human acts, rerun the metrics and logs that showed the fault. Use Microsoft's verify-observability-fix for agreed thresholds.

11. **Report.** Hand the UTC timeline and cause to incident-response.

## Reference Material
- [Azure Resource Health](https://learn.microsoft.com/azure/service-health/resource-health-overview), [activity log](https://learn.microsoft.com/azure/azure-monitor/platform/activity-log), [KQL](https://learn.microsoft.com/kusto/query/)
- `docs/azure.md` for setup and permissions

## Notes
- The activity log covers the control plane. Data-plane changes need resource logs, which are off until diagnostic settings enable them.
- Empty results can mean no access or no diagnostic setting. Say which one you checked.
- Log ingestion lags by minutes, so recent silence is not recovery.
