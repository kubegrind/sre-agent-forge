# Daily Usage

How to actually use this repo's skills, agent, and scripts in day-to-day work — not just what's in `skills/`, but how they show up in a real session.

## 1. Make skills available where you work

Skills only activate in a Claude Code session whose working directory can see them. Two ways to get that:

**A. Project-local (default, no setup)** — clone or work inside `sre-agent-forge` itself, or copy/symlink the specific `skills/<name>/` folders you need into another project's own `skills/` or `.claude/skills/` directory.

**B. Global, every project on this machine** — symlink the whole `skills/` directory into `~/.claude/skills/` once:

```powershell
New-Item -ItemType SymlinkDirectory `
  -Path "$env:USERPROFILE\.claude\skills" `
  -Target "D:\Kubegrind\sre-agent-forge\skills"
```

(Not yet done as of this writing — `~/.claude/skills/` doesn't exist on this machine. Run the above once if you want kubegrind/Granite/other repos to see these skills automatically without copying anything.)

## 2. How a skill actually fires

You don't run skills like commands. Just describe the problem in plain language — Claude Code matches your request against every skill's `description` field and loads the matching one automatically:

- "pod is crashlooping on EKS" → `kubernetes-troubleshooting`
- "review this terraform plan before I apply" → `terraform-review`
- "why did this CloudWatch alarm not fire" → `aws-observability-monitoring`
- "our AI feature's costs are climbing" → `llm-cost-optimizer`

If it doesn't fire and you know which one applies, name it directly: "use the `aws-incident-response` skill to dig into this."

## 3. Invoking the agent

`.claude/agents/kubernetes-troubleshooter.md` is a real subagent, not a skill — invoke it explicitly via the `Agent` tool ("use the kubernetes-troubleshooter agent on this") when you want a full read-investigate-report pass rather than inline guidance. It loads `kubernetes-troubleshooting` itself and hands off to `aws-eks-ecs-ops`/`argo-rollout-strategy` as needed — see `docs/agent-template.md` for the format if you want to build another one.

For live data, configure the MCP servers first (`docs/setup.md`). The agent then uses `kubernetes-mcp` tools and falls back to read-only `kubectl` without them.

## 4. Running the scripts directly

Six skills ship a small stdlib-only Python script for math you don't want re-derived by hand each time. Run them straight from the shell, no dependencies to install:

```bash
python skills/slo-architect/scripts/error_budget_calculator.py --target 99.9 --window-days 30
python skills/chaos-engineering/scripts/blast_radius_calculator.py scope --fleet-size 200 --radius-pct 5 --first-run
python skills/feature-flags-architect/scripts/flag_debt_scanner.py flags.json
python skills/kubernetes-operator/scripts/capability_level_classifier.py --seamless-upgrades --metrics
python skills/llm-cost-optimizer/scripts/token_cost_calculator.py --input-tokens 5000 --output-tokens 800 --input-price-per-1m 3.00 --output-price-per-1m 15.00
python skills/code-review-security-report/scripts/risk_score_aggregator.py findings.json
```

`--help` on any of them shows the full flag list. Claude will usually run these for you as part of using the skill — you only need the commands above if you want the numbers yourself, outside a session.

## 5. Quick reference by moment in the day

| When this happens | Reach for |
|---|---|
| Pod crashing, pending, or a deployment stuck on Kubernetes | `kubernetes-troubleshooting` |
| Same, but it traces to an AWS-managed cause (IRSA, VPC CNI, Fargate) | `aws-eks-ecs-ops` |
| ArgoCD app OutOfSync/Degraded, or designing a canary rollout | `argo-rollout-strategy` |
| Something's down right now, need to triage and stabilize | `incident-response` (+ `aws-incident-response` for AWS evidence) |
| Reported bug, need root cause before writing a fix | `bugfix-investigation` |
| About to `terraform apply`, or reviewing a plan/PR | `terraform-review` |
| Scaffolding a new Terraform module or its CI pipeline | `terraform-authoring` |
| Same but CDK/CloudFormation | `aws-iac-cdk-cloudformation` |
| No alarm fired for something that should have paged | `aws-observability-monitoring` |
| Setting a reliability target or reviewing an SLO | `slo-architect` |
| Planning a deliberate failure-injection test/gameday | `chaos-engineering` |
| Shipping something behind a flag, or cleaning up stale ones | `feature-flags-architect` |
| Writing/reviewing a Dockerfile or docker-compose setup | `docker-development` |
| Building or reviewing a Helm chart | `helm-chart-builder` |
| Building a Kubernetes Operator/CRD | `kubernetes-operator` |
| IAM policy review, or "is this safe to expose" | `aws-iam-security-review` |
| Code review before merge (quality/resilience/security) | `code-review-quality`, `code-review-resilience`, `code-review-security-auth`, `code-review-security-data`, `code-review-security-llm` |
| Full security audit for a report/compliance ask | `code-review-security-report` |
| .NET service slow/leaking/hanging | `dotnet-diagnostics` |
| .NET build failing or slow | `dotnet-build-diagnostics` |
| NuGet conflict or vulnerability | `dotnet-dependency-management` |
| Upgrading a .NET target framework | `dotnet-upgrade-migration` |
| EF Core review, slow query, N+1 | `dotnet-data-access` |
| LLM feature costing too much | `llm-cost-optimizer` |
| LLM feature security review | `code-review-security-llm` |
| Ready to open/land a PR | `publish-changes` |
| Adding a new skill or agent to this repo | `create-skill` / `create-custom-agent` |

## 6. Keeping it working

Run a repo-wide consistency check periodically (frontmatter matches folder name, no broken cross-links, no missing sections) — `python scripts/validate_repo.py` covers the structural part and runs in CI; ask Claude to "deep dive check the repo" and it'll run the same checks used throughout this repo's history. See `docs/design/skill-and-agent-conventions.md` for the rules a new skill is expected to follow before it gets merged.
