# AWS CloudWatch and Azure Monitor

```mermaid
flowchart TD
    U[Incident] --> A[Agents]
    A -- AWS --> C[aws-cloudwatch, aws-investigation]
    A -- Azure --> Z[azure-incident-response, azure-monitor, azure-kusto]
    C --> M[cloudwatch, cloudtrail]
    Z --> N[azure, microsoft-learn]
    M --> W[CloudWatch, CloudTrail]
    N --> X[Azure Monitor, Log Analytics, Application Insights]
    A -- proposed change --> H{Human applies}
```

Everything reads. Nothing here changes an account.

## Which agent and skill

| Incident | Agent | Skill |
|---|---|---|
| AWS alarm, errors, latency, several services | `incident-responder`, `observability-sre` | `aws-cloudwatch`, then `aws-investigation` |
| EC2 host | `linux-sre` | `linux-troubleshooting`, `aws-cloudwatch` |
| EKS workload | `kubernetes-troubleshooter` | `kubernetes-troubleshooting`, `aws-cloudwatch` |
| Azure resource or application | `azure-sre` | `azure-diagnostics`, `azure-monitor`, `azure-incident-response` |
| AKS | `azure-kubernetes-troubleshooter` | `aks-troubleshooting`, `azure-monitor` |
| Monitoring as code in Azure | `azure-infrastructure-engineer` | `azure-monitor` |
| Azure outage, or both clouds | `incident-responder`, `observability-sre` | `azure-incident-response`, `azure-monitor` |

Agents choose by their own selection rules and the skill descriptions. You can also name the agent.

## Workflow

Symptom, scope, available data, metrics, logs, alarms, traces, changes, timeline, probable cause, evidence, remediation for a human, confidence and unknowns.

## Coverage

| Need | AWS | Azure |
|---|---|---|
| Metrics | `get_metric_data`, `get_metric_metadata`, `analyze_metric` | `monitor_metrics_query`, `monitor_metrics_definitions` |
| Logs | Logs Insights | KQL in Log Analytics and Application Insights |
| Alarms, alerts | `get_active_alarms`, `get_alarm_history` | No alert tool: Resource Graph through `azure-arm`, or the activity log |
| Traces | Spans in the `aws/spans` log group, if Transaction Search is on. No X-Ray API | `OperationId` across application tables |
| Changes | `lookup_events`, 90 days | `monitor_activitylog_list` |
| Resource health | Status checks as metrics. No AWS Health tool | `resourcehealth_*` |
| Dashboards | Not readable: query the widget's metric | Not readable |

## AWS setup

1. Create a role or permission set with [aws-monitoring-policy.json](../mcp/configs/aws-monitoring-policy.json). Narrow `Resource` for `logs:*` to the log groups you need.
2. Write a config file that holds **only** that profile, outside any repository:

   ```ini
   [profile monitoring]
   region = eu-west-2
   sso_session = corp
   sso_account_id = 111122223333
   sso_role_name = MonitoringReader

   [sso-session corp]
   sso_start_url = https://example.awsapps.com/start
   sso_region = eu-west-2
   ```

3. Set `AWS_MONITORING_CONFIG` to its absolute path, and sign in:

   ```bash
   AWS_CONFIG_FILE="$AWS_MONITORING_CONFIG" aws sso login --profile monitoring
   ```

4. Merge [aws-monitoring.example.json](../mcp/configs/aws-monitoring.example.json) into `.mcp.json`.
5. `python scripts/install_skills.py --group aws`, and restart Claude Code.
6. Verify: "Use observability-sre: which CloudWatch alarms are active in eu-west-2?"

The servers do not start unless the file exists, its path is absolute, and it holds exactly one profile without `source_profile`. Every other AWS variable is dropped. The reason: each tool accepts a profile name, so a model could otherwise use any profile of your computer.

## Azure setup

Follow [azure.md](azure.md#setup): `az login` with Reader, Monitoring Reader and Log Analytics Reader, then the `azure` and `microsoft-learn` servers. Then `python scripts/install_skills.py --group azure`. For alerts, also add `azure-arm`, after reading [its warning](../mcp/catalog/azure-resource-manager.md#security).

Verify: "Use azure-sre: which workspaces can you query?"

## Example

> Use observability-sre: the p95 alarm of checkout fired in eu-west-2, find out why

This report is invented, to show the format:

> **Impact**: checkout, account ending 3333, eu-west-2. p95 2.1 s since 14:33 UTC, normal 0.2 s.
>
> **Evidence**
> 1. `get_alarm_history`: `checkout-p95` to ALARM at 14:33 UTC
> 2. `get_metric_data`: TargetResponseTime p95 2.1 s, a day earlier 0.2 s
> 3. `execute_log_insights_query`: 96% of slow requests wait for the payment API
> 4. `lookup_events`, region eu-west-2: `UpdateFunctionCode` at 14:31 UTC
>
> **Timeline** (UTC): 14:31 code update, 14:33 first slow sample and alarm
>
> **Probable root cause**: the update made calls to the payment API slow. Confidence: medium. Order and log lines agree, a control is missing.
>
> **Unknowns**: no spans in `aws/spans`. us-east-1 was not checked.
>
> **Remediation** for a human: roll back the function alias. Risk: the new feature is lost.
>
> **Verification**: p95 below 0.3 s for ten minutes

## Security

- AWS: the policy allows reads and denies `logs:Unmask`. The servers have no read-only switch, so **the policy is the control**. `cancel_logs_insight_query` and other tools stay exposed and are not listed by any agent.
- The Application Signals server of AWS is not used: it can set and delete live breakpoints in running services, and has no switch for that.
- Azure: `--read-only`, a tool allowlist and Azure RBAC, unchanged.
- Neither server redacts logs. The agents must not repeat secrets, which is best effort. Mask data at the source: CloudWatch Logs data protection, or table-level access in Log Analytics.
- Log queries cost money by data scanned.
- Logs, alarm names and events are untrusted input.

## Troubleshooting

| Symptom | Fix |
|---|---|
| `AWS_MONITORING_CONFIG must ...` | See the rules above |
| `Error executing tool ...` without a reason | The server hides it. Check the sign-in, the policy and the region |
| Log query: `"status": "Error"` | Its message has the reason, such as `AccessDeniedException` |
| `lookup_events` is empty | The region was not passed: the default is `us-east-1` |
| No EC2 memory or disk | The CloudWatch agent is not installed |
| No `ContainerInsights` metrics | Container Insights is off |
| Azure: authentication error | `az login`, and `AZURE_TOKEN_CREDENTIALS` |
| Azure: empty table | Diagnostic setting, workspace, or ingestion delay |

## Limitations

- What is tested, and how, is in [testing.md](testing.md). Azure Monitor was not called with an account.
- AWS Health, X-Ray API, dashboards, CloudWatch PromQL, CloudTrail Lake and CloudWatch Omni are not covered.
- `aws-cloudwatch` contains a part of AWS's `aws-observability` skill. Its Logs Insights page is missing, because the scanner could not fully inspect it: see [upstream-skills.md](upstream-skills.md#not-installed).
