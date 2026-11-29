# AWS CloudWatch and CloudTrail

**Status:** Official. Published by AWS (AWS Labs).

## Repository
https://github.com/awslabs/mcp: `src/cloudwatch-mcp-server` (PyPI `awslabs.cloudwatch-mcp-server` 0.3.2) and `src/cloudtrail-mcp-server` (PyPI `awslabs.cloudtrail-mcp-server` 0.1.2), Apache-2.0.

## Installation
`uvx` downloads the pinned versions. Dependencies are resolved as of a fixed date, and not locked by hash.

## Configuration
Server names `cloudwatch` and `cloudtrail` in [aws-monitoring.example.json](../configs/aws-monitoring.example.json). One variable, `AWS_MONITORING_CONFIG`: see [docs/cloud-monitoring.md](../../docs/cloud-monitoring.md#aws-setup).

## Authentication
One profile in a config file of its own, preferably IAM Identity Center. `source_profile` is refused, because it needs a second profile. Instance metadata is off.

## Capabilities
| Tools | State |
|---|---|
| `get_active_alarms`, `get_alarm_history`, `get_metric_data`, `get_metric_metadata`, `analyze_metric` | Used |
| `describe_log_groups`, `analyze_log_group`, `execute_log_insights_query`, `get_logs_insight_query_results` | Used |
| `lookup_events` | Used |
| `cancel_logs_insight_query`, `execute_cwl_insights_batch`, `recommend_indexes_*`, `get_recommended_metric_alarms`, PromQL tools | Exposed, not listed by any agent |
| `lake_query`, `get_query_status`, `get_query_results`, `list_event_data_stores` | Exposed, not listed by any agent |

The servers publish no read-only annotations. The API calls of the used tools were read in these versions, and only read. `scripts/check_mcp_tools.py` refuses another version without a new review.

## Permissions
[aws-monitoring-policy.json](../configs/aws-monitoring-policy.json). It allows reads only, and denies `logs:Unmask`.

## Security
- **Each CloudWatch tool accepts `profile_name`.** The start command accepts only a file with one profile and drops all other AWS variables, so a model cannot choose another account.
- There is no read-only switch. IAM is the control.
- Errors of most tools hide their reason. `lookup_events` uses `us-east-1` unless `region` is passed.
- Logs are not redacted, and can hold secrets and personal data.
- Logs Insights is billed by data scanned.
- `cloudwatch-applicationsignals-mcp-server` is not used: `create_instrumentation` and three delete tools change running services, and cannot be turned off.

## Related agents
`incident-responder`, `observability-sre`, `linux-sre`, `kubernetes-troubleshooter`

## Related skills
`aws-cloudwatch`, `aws-investigation`, `aws-incident-response`, `aws-observability-monitoring`
