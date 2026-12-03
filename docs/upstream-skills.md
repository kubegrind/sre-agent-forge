# Upstream skills

```mermaid
flowchart LR
    U[Pinned upstream commit] --> H{Hash, signature,<br/>license, static checks}
    H -- match --> S{Recorded review}
    S -- approved --> I[Git-ignored folder<br/>in skills/]
    H -- differ --> X[Refused]
    S -- missing --> X
```

Upstream skills belong to their publishers. They are installed with their licenses, unmodified except for [declared modifications](#modifications), and this repository stores no copy. [`skills/upstream.lock.json`](../skills/upstream.lock.json) records the source, commit, hash, license, dependencies and review of each one.

## Install

You need Python 3.11 or later, and [uv](https://docs.astral.sh/uv/) for signature checks and scans.

```bash
python scripts/install_skills.py                       # list
python scripts/install_skills.py --group linux         # one group
python scripts/install_skills.py red-hat-diagnostics   # one skill
python scripts/install_skills.py --all --scan          # everything, scanned before installing
python scripts/install_skills.py --all --check         # verify what is installed
python scripts/install_skills.py --group linux --remove
```

Restart Claude Code afterwards.

## Labels

| Label | Meaning |
|---|---|
| Official upstream | Published by the vendor of the product, or by its engineering organization. Not a support commitment |
| Community upstream | Published by someone else. None is installed today |
| Adapted | Rewritten here from a named source; see [skills/README.md](../skills/README.md) |
| Original | Written here: `linux-troubleshooting`, `gpu-kubernetes-troubleshooting`, `azure-incident-response`, `azure-rbac-review` and others without a named source |

## Sources

| Source | Publisher | Commit | License | Verification |
|---|---|---|---|---|
| [microsoft/azure-skills](https://github.com/microsoft/azure-skills) | Microsoft | `784702099804` | MIT | Hash |
| [MicrosoftDocs/Agent-Skills](https://github.com/MicrosoftDocs/Agent-Skills) | Microsoft | `9b16b5c7c771` | CC-BY-4.0 and MIT | Hash |
| [aws/agent-toolkit-for-aws](https://github.com/aws/agent-toolkit-for-aws) | AWS | `909552d73bb7` | Apache-2.0 | Hash |
| [NVIDIA/skills](https://github.com/NVIDIA/skills) | NVIDIA | `de63a5c968f1` | Apache-2.0 and CC-BY-4.0 | Hash and NVIDIA signature |
| [RHEcosystemAppEng/agentic-plugins](https://github.com/RHEcosystemAppEng/agentic-plugins) | Red Hat Ecosystem Engineering | `89ba2311fa91` | Apache-2.0 | Hash |
| [ansible/aap-skills](https://github.com/ansible/aap-skills) | Ansible (Red Hat) | `1090eb3e2fb6` | Apache-2.0 | Hash |
| [prometheus/prometheus-mcp](https://github.com/prometheus/prometheus-mcp) | Prometheus | `7c35348e5368` | Apache-2.0 | Hash |
| [grafana/skills](https://github.com/grafana/skills) | Grafana Labs | `8fb72a527961` | Apache-2.0 | Hash |
| [docker/skills](https://github.com/docker/skills) | Docker | `2d71e50eb001` (release v0.3.1) | Apache-2.0 | Hash |

## Skills

All are official upstream, and `aws-cloudwatch` is adapted. `python scripts/install_skills.py` marks skills that are guidance only. The Azure skills are in [azure.md](azure.md#official-skills).

| Skill | Group | Use | Needs |
|---|---|---|---|
| `dynamo-troubleshoot` | `gpu-ai` | NVIDIA Dynamo deployments | NVIDIA Dynamo, `kubectl` |
| `runai-diagnose-failed-workload` | `gpu-ai` | One failed Run:ai workload. **Guidance only** | Run:ai and its MCP server, not configured here |
| `runai-get-cluster-health-summary` | `gpu-ai` | Run:ai cluster and node health. **Guidance only** | Run:ai and its MCP server, not configured here |
| `runai-get-utilization-overview` | `gpu-ai` | GPU use by project, department and pool. **Guidance only** | Run:ai and its MCP server, not configured here |
| `runai-get-workload-health-summary` | `gpu-ai` | Run:ai workload health. **Guidance only** | Run:ai and its MCP server, not configured here |
| `red-hat-diagnostics` | `linux` | What to collect for a Red Hat support case | A Red Hat product |
| `red-hat-cve-explainer` | `linux` | A CVE in Red Hat terms | Red Hat CVE pages or its MCP server |
| `red-hat-product-lifecycle` | `linux` | Support phase of a Red Hat product | Access to access.redhat.com |
| `resolution-advisor` | `ansible` | Advice for a classified AAP job error | A classified error |
| `aap-platform-health-check` | `ansible` | AAP health | AAP 2.5 or later, `aap-mcp`, Platform Auditor |
| `aap-pre-upgrade-readiness` | `ansible` | AAP upgrade readiness | Same |
| `aap-supportability-assessment` | `ansible` | AAP supportability | Same |
| `aap-validate-deployment-topology` | `ansible` | AAP topology | Same |
| `aap-effective-access-review` | `ansible` | Access of one AAP user or team | Same |
| `aws-cloudwatch` | `aws` | CloudWatch and CloudTrail. Adapted: part of an official skill | AWS read access |
| `aws-investigation` | `aws` | Proving findings on AWS | AWS read access |
| `check-system-health` | `observability` | Prometheus and target health | Prometheus MCP server |
| `find-top-resource-consumers` | `observability` | Ranking consumers | Same |
| `investigate-error-rates` | `observability` | Failing requests | Same |
| `optimize-high-cardinality` | `observability` | Finding the label | Same |
| `troubleshoot-missing-data` | `observability` | Missing metrics | Same |
| `tune-prometheus-config` | `observability` | Prometheus performance | Same |
| `promql` | `observability` | Writing and fixing queries | Prometheus or compatible |
| `prometheus-cardinality-troubleshooter` | `observability` | Safe remediation of cardinality | Same |
| `docker-build-strategies` | `docker` | Writing and reviewing Dockerfiles: multi-stage, cache, secrets, non-root | Docker 23.0 or later |
| `docker-compose-patterns` | `docker` | Writing and reviewing `compose.yaml` | Docker Compose v2 |
| `docker-destructive-guardrails` | `docker` | When `rm`, `kill`, `stop` and `prune` need confirmation | Docker CLI |
| `docker-docs` | `docker` | Current answers from Docker's documentation | The `docker-docs` MCP server or web access to docs.docker.com |

- Generic Linux, Ansible and GPU troubleshooting needs none of these products. `linux-troubleshooting`, `gpu-kubernetes-troubleshooting` and `ansible-automation-engineer` work without them. The GPU Operator, Dynamo, Run:ai, OpenShift AI and AAP are optional.
- The `aap-*` skills are for Ansible Automation Platform, not for Ansible in general.
- The Run:ai skills are guidance only: see [Run:ai](#runai).
- The `aap-*` skills are installed with one declared [modification](#modifications).
- `resolution-advisor` mentions skills that are not installed, such as `job-failure-analyzer`. Its three linked reference files are installed as plain files.

- The Prometheus skills are the runbooks of `prometheus-mcp`, at the commit of the release that is used. Some mention `config` and `flags`, which the example does not enable.
- `promql` shows a `labeldrop` of a label in one example. `prometheus-cardinality-troubleshooter` explains why not to do that, and the agent follows it.
- `prometheus-cardinality-troubleshooter` refers to Grafana Cloud skills that are not installed.

- The Docker skills are for writing images and Compose files and for guarding destructive commands. Diagnosing running containers is in the original skills listed in [docker.md](docker.md).
- They mention Docker skills that are not installed: `docker-project-foundations`, and the Sandboxes and Docker Agent skills, which are out of scope here.
- `docker-docs` sends search queries to Docker's public endpoint. Keep hostnames, logs and other private data out of them.
- `docker-destructive-guardrails` lets an agent remove its own stopped test containers without asking. `docker-sre` has no shell, so it only recommends commands.

## Run:ai

The Run:ai skills have no live integration here.

| Works | Does not work |
|---|---|
| Explaining what to collect and how to read it | Reading clusters, projects, quotas, workloads or metrics from Run:ai |
| Interpreting Run:ai output that the user supplies | Health, utilization or failure verdicts without that output |
| Kubernetes evidence through `kubernetes-mcp` | Anything that changes Run:ai |

The skills name the Run:ai MCP server as a requirement and stop without it. `ai-inference-sre` then reports `not assessed`. Their descriptions come from NVIDIA and are signed, so they describe what the skill does with that server. No Run:ai server was reviewed or approved for this repository, and nothing was tested against Run:ai.

## Modifications

| Skills | Change | Reason |
|---|---|---|
| `aws-cloudwatch` | Seven CloudWatch reference files of `aws-observability` and a [local entry page](overlays/aws-cloudwatch.md). Links to the PromQL file are replaced by text | The full skill has a critical scan result and scripts that set live breakpoints in running services |
| Five `aap-*` skills | The link to `../../context/output-format.md` becomes `references/output-format.md`, and [a local version](overlays/aap-output-format.md) of that file is added | The upstream file is outside each skill, so the link breaks after installation. The upstream file also offers saving reports, uploading them to Google Drive with a `gcloud` token, and an HTML template that is not part of the skill |

The upstream content is verified first. Then the declared replacement must match exactly once, the added file must match its hash, and the result must match `installed_sha256`. Each installed skill names the change in `UPSTREAM-MODIFICATIONS`. A skill signed by its publisher cannot be modified. With `include` in the lock file, only the named upstream files are installed. If upstream fixes the link, the modification stops applying, and the weekly audit reports it.

## Not installed

| Skill | Reason |
|---|---|
| `host-fact-inspector` | Reads host variables, which can hold credentials, and depends on skills that were not approved |
| `playbook-executor`, `remediation`, `model-deploy` | Change systems |
| `compute-sanitizer-diagnose-cuda-bugs` | Its signature does not verify against NVIDIA's root certificate |
| `review-prometheus-rules` | SkillSpector reports a high finding (P6) on the words "list_rules returns every rule group". It looks like a false positive. A maintainer has to decide |
| `dashboarding`, `alerting-irm` and other Grafana setup skills | Create or change dashboards, alerting or infrastructure |
| `profilecli-insights` | Pre-approves Bash commands |
| `grafana/skills` `prometheus` | Repeats `promql` |
| `aws-observability` as a whole, its Logs Insights and PromQL pages | Critical scan result. The scanner could not fully inspect the Logs Insights page, and reports a high finding in the PromQL page. A maintainer has to decide |
| `setting-up-cloudwatch-observability`, `setting-up-cloudwatch-alarm-notifications` | Change accounts and applications |
| `querying-aws-cloudwatch` | Needs the S3 Tables export, and has steps that enable it and grant access |
| `troubleshooting-application-failures` | Requires a tool that runs any AWS CLI command |
| Ansible development tools MCP server | Installs and runs tools, without read-only annotations |

## Checks

| Check | When |
|---|---|
| Full commit SHA, and a hash over every file | Install, CI |
| NVIDIA signature over every file, against a pinned root certificate | Install, CI |
| License files unchanged | Install, CI |
| No path traversal, links or special files. Links are followed only if the lock file names the target inside the same archive | Install, CI |
| `SKILL.md` is valid, defines no hooks, runs no command while loading, pre-approves no shell, write or wildcard tools, and has no hidden characters | Install, CI |
| Links stay inside the installed skill and resolve | Install, CI |
| Review is `approved` in the lock file | Install, CI |
| [SkillSpector](https://github.com/NVIDIA/SkillSpector) 2.13.7 without an LLM: no finding beyond the reviewed ones, no high or critical finding without an exception | `--scan`, CI |
| Upstream drift | Weekly report |

Nothing is installed if one selected skill fails. No option skips a check. The scan is optional at install time because the installed content has the same hash as the content that was scanned and reviewed.

These checks reduce risk and do not prove that a skill is safe. A skill is text that steers an agent: the agents' tool lists and your credentials are the real limits.

## Exceptions

SkillSpector reports high or critical findings in ten Microsoft skills that were already installed before the scan existed: `aks-troubleshooting`, `assess-observability-health`, `azure-advisor-cost-optimization`, `azure-diagnostics`, `azure-enterprise-infra-planner`, `azure-kubernetes`, `azure-resource-lookup`, `cost-analysis`, `cost-estimation` and `verify-observability-fix`.

The lines behind each finding were read and judged false positives, with AI assistance. The reasons are in the `exception` field of the lock file. A maintainer should confirm them. No skill from the other sources has a high or critical finding.

## Add a skill

1. Confirm the publisher, license and that no skill here already covers it.
2. Read every file. Reject it if it changes systems, reads credentials, sends data out, or pre-approves dangerous tools.
3. Add it to the lock file with `"status": "review-required"`, to `.gitignore` and to the table above.
4. Scan it, read each finding, and record the findings and your reasons.
5. Set `"status": "approved"` and run the [checks](contributing.md#checks).

## Update

```bash
python scripts/install_skills.py --relock <source> <commit>
```

A skill whose content changed loses its approval and cannot be installed until it is reviewed again. License and root certificate changes are refused: review them and edit their hashes by hand.

The weekly `upstream-audit` workflow reports new commits, changed, moved and removed skills, license changes, failed signatures and new findings. It only reads, and a person opens the pull request.
