# SRE Agent Forge

Claude skills, MCP servers, and AI agents built for real DevOps and SRE work. This repo is the working toolkit behind kubegrind, covering Kubernetes, Terraform, ArgoCD, cloud infrastructure, and incident response.

## Structure

```
sre-agent-forge/
  skills/          Claude skills, one folder per skill, each with a SKILL.md
  mcp-servers/     MCP servers for internal tools and cloud APIs
  agents/          Agent workflows combining skills and MCP tools
  docs/            Architecture notes and setup guides
  examples/        Reference infrastructure examples
```

## Skills

Each skill lives in its own folder under `skills/` with a `SKILL.md` describing what it does, when it triggers, and how to use it. See `docs/skill-template.md` for the format.

Code review:
- `code-review-quality` — architecture, SOLID, complexity, test coverage
- `code-review-resilience` — resilience and failure-handling review
- `code-review-security-auth` — auth/authz security review
- `code-review-security-data` — data and input security review
- `code-review-security-report` — code review reporting and logging

AWS (built from `aws/agent-toolkit-for-aws`):
- `aws-eks-ecs-ops` — EKS/ECS troubleshooting: scheduling, networking, autoscaling, rollouts
- `aws-iac-cdk-cloudformation` — CDK/CloudFormation authoring, review, deploy failures
- `aws-observability-monitoring` — CloudWatch alarms, dashboards, log-based alerting, X-Ray
- `aws-incident-response` — cross-service AWS incident triage using CloudTrail/Config/CloudWatch
- `aws-iam-security-review` — IAM policy review and account security guardrails

## MCP Servers

Each server is a standalone project under `mcp-servers/` with its own dependencies and README. Servers follow the FastMCP pattern used in `kubegrind/aol-mcp-server`.

## Agents

Agent workflows under `agents/` combine one or more skills and MCP tools into a repeatable process, for example a deployment check agent or a log triage agent.

## Setup

See `docs/setup.md` for local development and testing instructions.

## Status

Active development. Built and maintained by Muhammad Arslan, Senior DevOps and Platform Engineer.
