---
name: aws-incident-response
description: Investigate and drive a live AWS incident to resolution using CloudTrail, CloudWatch Logs/Metrics, AWS Config, and Health Dashboard, spanning multiple services and accounts. Use when the user says something is down or degraded in AWS production, asks "what changed", needs a timeline for a postmortem, or is actively triaging a paged alert.
---

# AWS Incident Response & Investigation

Use this skill to drive AWS production incidents from first alert to root cause, correlating signals across services rather than debugging one component in isolation.

## When to Use
- User reports a production outage or degradation and needs help triaging
- User asks "what changed" before an incident started
- Building a timeline or root-cause section for a postmortem
- Correlating an alarm firing with a specific deploy, config change, or infra event

## When Not to Use
- Single-component troubleshooting with an obvious cause already known (crashing pod, failed stack), use aws-eks-ecs-ops or aws-iac-cdk-cloudformation directly
- Setting up alarms/dashboards proactively (not during an active incident), use aws-observability-monitoring
- Security-specific investigation (suspected compromise, unauthorized access), still start here for triage but hand off to aws-iam-security-review for the permissions/policy angle
- Writing the final postmortem document, or the incident isn't AWS-specific (spans a non-AWS pipeline/vendor too), use incident-response for that framework — this skill feeds it the "what changed" evidence
- Pulled logs/CloudTrail/CloudWatch data is being forwarded to an external LLM for reasoning and needs redaction first, use llm-data-masking to design that pipeline
- Authoring or fixing a runbook for this failure mode so it's automatically matchable next time, use runbook-automation

## Relationship to incident-response
This skill is the AWS-specific evidence-gathering deep dive: CloudTrail/Config/CloudWatch/X-Ray correlation to find what changed and where the fault originated. incident-response is the general triage-mitigate-postmortem framework. Use incident-response to run the overall incident (impact, mitigation call, timeline, postmortem write-up), and drop into this skill for step 2's "what changed" investigation when the cause isn't obvious from deploy history alone.

## Steps

1. **Establish impact and timeline first.** What's broken, since when, for whom (all users, a region, a percentage). Get the earliest alarm timestamp or user report time — this anchors the investigation window.

2. **Check "what changed" before digging into logs**, in this order, scoped to the incident window:
   - Deployments (CI/CD history, ECS/EKS revision history, Lambda version aliases)
   - Infra changes via **CloudTrail** — filter by `EventTime` around the window, look for `Update*`, `Delete*`, `Put*`, `Modify*` events from unexpected actors or automation
   - Config drift via **AWS Config** timeline for the affected resources
   - Upstream AWS issues via **AWS Health Dashboard** / Personal Health Dashboard for the account/region
   - Scaling events (autoscaling activity, capacity exhaustion)

3. **Correlate with observability signals**: pull the CloudWatch metrics/alarms and X-Ray traces for the window (see aws-observability-monitoring for query patterns) to confirm which service tier first showed symptoms — this tells you where in the dependency chain the fault originated, not just where it surfaced.

4. **Narrow to root cause** by working backward from the first abnormal signal to the triggering change/event identified in step 2. State the causal chain explicitly: trigger → mechanism → user-facing symptom.

5. **Mitigate first, root-cause fully later** if the incident is still live: rollback, feature flag off, scale up, or fail over — whichever is fastest and safest — before pursuing a complete root cause. Confirm any mitigation action with the user before executing since these are production changes.

6. **Hand the findings back to incident-response**: the causal chain from step 4 and a UTC-timestamped list of what changed/when becomes the root cause and timeline sections of that skill's postmortem — don't rebuild the postmortem structure here.

## Reference Material
- AWS official docs: [AWS CloudTrail User Guide](https://docs.aws.amazon.com/awscloudtrail/latest/userguide/), [AWS Config Developer Guide](https://docs.aws.amazon.com/config/latest/developerguide/), [AWS Health Dashboard](https://docs.aws.amazon.com/health/latest/ug/) — authoritative for current event schemas and retention windows.
- `aws-agents-for-devsecops` plugin from `aws/agent-toolkit-for-aws` is built specifically for incident investigation and security scanning across the AWS API surface via the AWS MCP Server — prefer its live CloudTrail/Config/CloudWatch access over guessing.
- CloudTrail Lake or Athena-over-CloudTrail for querying beyond the 90-day console retention window.

## Notes
- Always work in UTC for incident timelines to avoid cross-timezone confusion in postmortems.
- Mitigation actions (rollback, scaling, failover) are production changes — confirm before executing, but don't let confirmation-seeking stall an active outage longer than necessary; state the proposed action and default to fastest safe path if the user says go.
- Don't declare root cause from correlation alone — confirm the causal mechanism (e.g. reproduce, or find the specific error tying the change to the symptom) before writing it into a postmortem.
