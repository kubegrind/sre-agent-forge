---
name: aws-observability-monitoring
description: Set up or improve monitoring, dashboards, alarms, and log-based alerting on AWS using CloudWatch (metrics, logs, alarms, dashboards, Synthetics, Contributor Insights) and X-Ray tracing. Use when the user wants to add an alarm, build a dashboard, reduce alert noise, instrument tracing, or asks why they had no visibility into an incident.
---

# AWS Observability & Monitoring (CloudWatch / X-Ray)

Build and tune metrics, logs, alarms, dashboards and tracing on AWS.

## When to Use
- User wants to add or fix a CloudWatch alarm, dashboard, or metric filter
- Alert fatigue — too many low-value pages, or a real incident had no alarm
- User wants log-based alerting (metric filters on CloudWatch Logs, log insights queries)
- Setting up distributed tracing (X-Ray) across Lambda/ECS/EKS services
- Post-incident: "why didn't we get paged for this"

## When Not to Use
- Actively investigating a live incident using existing logs/traces/CloudTrail across services, use aws-incident-response instead, with aws-cloudwatch for the queries (see docs/upstream-skills.md)
- Container scheduling/networking troubleshooting itself, use aws-eks-ecs-ops instead (this skill covers instrumenting visibility into that layer, not fixing it)
- Setting a reliability target, error budget, or burn-rate alert design specifically, use slo-architect instead — that skill defines the target, this one builds the underlying alarm/dashboard infrastructure
- Cost anomaly alerting specifically (not operational health), use cloud-cost-optimization instead for the spend-alerting design, this skill for operational alarms
- Structuring the runbook an alarm should name so an agent can automatically match and follow it, use runbook-automation — this skill decides when to alert and what runbook to point to, that skill makes the runbook itself agent-actionable

## Steps

1. **Identify the signal type needed**: infrastructure metric (CPU, memory, latency), application metric (custom business metric via EMF or PutMetricData), log-derived signal (error rate from log lines), or trace-derived signal (p99 latency, error rate by service).

2. **For alarms**, follow symptom-based alerting: alarm on user-facing impact (error rate, latency SLO breach, queue depth/age) before alarming on causes (CPU, disk). Set:
   - A statistic and period that won't flap on normal noise (prefer `p90`/`p99` over `Average` for latency; use `anomaly detection` bands for metrics with daily/weekly seasonality).
   - `evaluationPeriods`/`datapointsToAlarm` tuned so a single blip doesn't page, but a real regression does within the team's target detection time.
   - A clear alarm name and description stating what action to take, routed to the right SNS topic/on-call tool.

3. **For dashboards**, group by user journey or service boundary, not by AWS resource type. Put the "is it broken" signals (error rate, latency, saturation, traffic — the four golden signals) at the top, resource-level metrics below.

4. **For log-based alerting**, write a metric filter pattern that's specific enough to avoid false positives (match structured fields, not loose substring matches), then alarm on the derived metric like any other.

5. **For tracing**, ensure X-Ray (or OpenTelemetry with the AWS Distro) is enabled on the compute layer (Lambda: `Tracing: Active`; ECS/EKS: sidecar or daemon), and that trace propagation headers cross service boundaries so a single request is traceable end to end.

6. **Reduce noise**: for every new alarm proposed, ask whether it's actionable (someone would do something different because of it) — if not, make it a dashboard panel, not a page.

## Reference Material
- AWS official docs: [Amazon CloudWatch User Guide](https://docs.aws.amazon.com/AmazonCloudWatch/latest/monitoring/) (alarms, metric filters, anomaly detection), [AWS X-Ray Developer Guide](https://docs.aws.amazon.com/xray/latest/devguide/) (tracing), [CloudWatch Logs Insights query syntax](https://docs.aws.amazon.com/AmazonCloudWatch/latest/logs/CWL_QuerySyntax.html).
- `aws-core` plugin from `aws/agent-toolkit-for-aws` includes observability tooling and CloudWatch guidance via the AWS MCP Server.

## Notes
- Prefer metric filters and structured logging over parsing free-text logs at alert time.
- Every alarm should name the runbook or next action in its description — an alarm with no action is noise.
- Don't duplicate alarms already covered by a managed service's built-in health checks (e.g. ALB target health) unless adding real value.
