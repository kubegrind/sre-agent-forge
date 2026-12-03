# Skills

One folder per skill, each with a `SKILL.md`. Format: `docs/skill-template.md`.

## Live skills

Code review, converted from kubegrind/Claude-Code-Reviewing-Prompts
- code-review-quality, architecture, SOLID, design patterns, naming, complexity, duplication, testing
- code-review-resilience, error handling, exception flow, fault tolerance, retries, circuit breakers
- code-review-security-auth, authentication, authorization, session, cookies, secrets management
- code-review-security-data, input validation, database security, API and infrastructure, file handling, business logic
- code-review-security-report, project mapping, executive report assembly, logging and monitoring (ships risk_score_aggregator.py)
- code-review-security-llm, OWASP LLM Top 10, prompt injection, excessive agency, output handling

Infrastructure and platform
- kubernetes-troubleshooting, pod crashes, scheduling, networking, node pressure, RBAC
- linux-troubleshooting, CPU, memory, disk, systemd, network, DNS, SSH, packages, kernel, original
- host-metrics, CPU, memory, disk, I/O and network of hosts with PromQL, original
- kubernetes-metrics, pods, limits, throttling, OOM, nodes with PromQL, original
- latency-investigation, percentiles, saturation, dependencies, releases, original
- alert-investigation, firing, flapping and silent alerts, rule health, original
- grafana-investigation, dashboards, panels, data sources, annotations, original
- incident-metrics-correlation, timeline of symptoms, deployments and restarts, original
- gpu-kubernetes-troubleshooting, GPU scheduling, device plugin, GPU Operator, DCGM, CUDA compatibility, original
- terraform-review, state safety, IAM least privilege, plan review, module design
- terraform-authoring, module scaffolding, testing strategy, state backend and CI/CD setup, built from antonbabenko/terraform-skill
- argo-rollout-strategy, ArgoCD sync state, blue-green and canary rollouts, selfHeal behavior
- incident-response, live incident triage and mitigation, postmortem writing
- bugfix-investigation, root-cause-before-fix workflow for reported bugs, picked from local claude-code-skills repo
- runbook-automation, structuring runbooks so an agent can automatically match, follow, and safely automate them during an incident

AWS, built from aws/agent-toolkit-for-aws
- aws-eks-ecs-ops, EKS/ECS scheduling, networking, autoscaling, rollout troubleshooting
- aws-iac-cdk-cloudformation, CDK/CloudFormation authoring, review, deploy failures, drift
- aws-observability-monitoring, CloudWatch alarms, dashboards, log-based alerting, X-Ray tracing
- aws-incident-response, cross-service AWS incident triage via CloudTrail/Config/CloudWatch
- aws-iam-security-review, IAM policy review, least privilege, account security guardrails

Docker, original. Docker's official skills for Dockerfiles, Compose files and destructive commands are upstream (`--group docker`); see `docs/docker.md`
- docker-runtime-troubleshooting, exit codes, restart loops, OOM kills, health checks, CPU, disk, DNS and network of containers on one engine
- docker-compose-operations, failing Compose projects: dependencies, service networking, volumes, safe recovery
- docker-registry-operations, pull and push failures on Docker Hub, ECR, ACR and private registries, rate limits, tags and digests
- docker-security, privileged containers, capabilities, seccomp, host namespaces, the Docker socket, daemon settings, secrets in the environment
- docker-supply-chain-security, Scout and other scanners, SBOMs, provenance, cosign and Notation, base images, Docker Content Trust retirement

Azure, custom
- azure-incident-response, cross-service Azure incident evidence via Resource Health, Azure Monitor, activity log and deployments
- azure-rbac-review, Azure role assignments, managed identities, least privilege, authorization failures

Upstream, not stored here: 43 skills from AWS, Microsoft, NVIDIA, Red Hat, Ansible, Prometheus and Grafana, installed by `scripts/install_skills.py`, listed in `docs/upstream-skills.md` and `docs/azure.md`

.NET, ops-relevant subset built from dotnet/skills
- dotnet-diagnostics, runtime performance investigation, dotnet-trace/dump/counters/gcdump, CPU/memory/hang/GC
- dotnet-build-diagnostics, MSBuild failures and slow builds, binlog analysis
- dotnet-dependency-management, NuGet version conflicts, vulnerability audit, central package management, lock files
- dotnet-upgrade-migration, target framework upgrades, breaking change assessment, multi-project sequencing
- dotnet-data-access, EF Core review, N+1 detection, migration safety, query performance

Platform engineering, picked from alirezarezvani/claude-skills
- slo-architect, SLO/SLI definition, error budgets, multi-window burn-rate alerting (ships error_budget_calculator.py)
- chaos-engineering, fault injection experiment design, blast radius, abort criteria, gamedays (ships blast_radius_calculator.py)
- kubernetes-operator, CRD design, reconcile loop patterns, operator capability levels (ships capability_level_classifier.py)
- helm-chart-builder, chart scaffolding, values.yaml design, template helpers, chart security hardening
- feature-flags-architect, flag taxonomy, rollout planning, kill switches, flag debt cleanup (ships flag_debt_scanner.py)
- docker-development, Dockerfile/compose optimization, multi-stage builds, image security hardening
- llm-cost-optimizer, model selection, prompt caching, token budgets, per-feature cost tracking (ships token_cost_calculator.py)
- llm-data-masking, reversible masking of sensitive infra identifiers before sending logs/metrics/traces to an external LLM, restore on output, picked from Tracer-Cloud/opensre's masking feature

CI/CD, picked from wdm0006/python-skills' common/github-actions
- github-actions-efficiency, runner OS cost, trigger hygiene, concurrency cancellation, caching, matrix discipline, cron audits

MLOps and cloud operations, picked from VoltAgent/awesome-claude-code-subagents
- mlops-engineering, model versioning/registry, serving path design, drift detection, retraining and rollback
- cloud-cost-optimization, rightsizing, reserved/spot strategy, storage tiering, idle resource cleanup, DR cost tradeoffs
- cloud-networking, VPC/subnet design, routing, DNS, peering/transit gateway, security group and NACL review
- database-administration, HA/replication, backup and DR, engine-level performance tuning, capacity planning
- terragrunt-patterns, DRY multi-environment structure, dependency blocks, run-all ordering

Delivery workflow
- publish-changes, CodeRabbit review, PR creation, and working through review and CI results
- session-continuity, recover and maintain engineering context across Claude Code sessions via CLAUDE.md and dated session summaries

Meta, scaffolding for this repo itself, pattern from dotnet/skills' .agents/skills
- create-skill, scaffold a new skills/<name>/SKILL.md, keep skills/README.md and cross-links in sync
- create-custom-agent, scaffold a new .claude/agents/<name>.md, keep the README agent table in sync
