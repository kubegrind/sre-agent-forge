# Agents

This folder documents higher-level agent *workflows* — narrative READMEs describing a process that may span multiple skills and MCP tools. Structure:

```
agents/
  <agent-name>/
    README.md, what it does, what it depends on, how to run it
```

For an actual invocable Claude Code subagent (one the `Agent` tool can pick up directly), see `.claude/agents/*.md` instead — that's the real loadable format, documented in `docs/agent-template.md`. A folder here can point at one or more `.claude/agents/*.md` files it composes.

Live subagents:
- `kubernetes-troubleshooter` (`.claude/agents/kubernetes-troubleshooter.md`) — full read-investigate-report pass on a Kubernetes workload problem, loads `kubernetes-troubleshooting` and hands off to `aws-eks-ecs-ops`/`argo-rollout-strategy` as needed
- `incident-responder` (`.claude/agents/incident-responder.md`) — runs a production incident end to end (triage, root cause, mitigation proposal, postmortem), loads `incident-response` + `aws-incident-response`, hands off Kubernetes-level diagnosis to `kubernetes-troubleshooter`
- `terraform-engineer` (`.claude/agents/terraform-engineer.md`) — reviews or scaffolds Terraform/OpenTofu, loads `terraform-review` for pre-apply review and `terraform-authoring` for new module/pipeline work
- `security-auditor` (`.claude/agents/security-auditor.md`) — orchestrates a full-codebase security audit across `code-review-security-auth`/`-data`/`-llm`/`-resilience` and assembles the executive report via `code-review-security-report`

## Planned agents
- deployment-agent, checks ArgoCD sync status then reports drift
- log-triage-agent, pulls logs across services and summarizes root cause
- cost-audit-agent, scans AWS spend weekly and flags anomalies
