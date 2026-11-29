# Upstream skills

```mermaid
flowchart LR
    U[Pinned upstream commit] --> H{Hash, signature,<br/>license, static checks}
    H -- match --> S{Recorded review}
    S -- approved --> I[Git-ignored folder<br/>in skills/]
    H -- differ --> X[Refused]
    S -- missing --> X
```

Upstream skills belong to their publishers. They are installed unmodified, with their licenses, and this repository stores no copy. [`skills/upstream.lock.json`](../skills/upstream.lock.json) records the source, commit, hash, license, dependencies and review of each one.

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
| [NVIDIA/skills](https://github.com/NVIDIA/skills) | NVIDIA | `de63a5c968f1` | Apache-2.0 and CC-BY-4.0 | Hash and NVIDIA signature |
| [RHEcosystemAppEng/agentic-plugins](https://github.com/RHEcosystemAppEng/agentic-plugins) | Red Hat Ecosystem Engineering | `89ba2311fa91` | Apache-2.0 | Hash |
| [ansible/aap-skills](https://github.com/ansible/aap-skills) | Ansible (Red Hat) | `1090eb3e2fb6` | Apache-2.0 | Hash |

## Skills

All are official upstream. The Azure skills are in [azure.md](azure.md#official-skills).

| Skill | Group | Use | Needs |
|---|---|---|---|
| `dynamo-troubleshoot` | `gpu-ai` | NVIDIA Dynamo deployments | NVIDIA Dynamo, `kubectl` |
| `runai-diagnose-failed-workload` | `gpu-ai` | One failed Run:ai workload | Run:ai and its MCP server |
| `runai-get-cluster-health-summary` | `gpu-ai` | Run:ai cluster and node health | Run:ai and its MCP server |
| `runai-get-utilization-overview` | `gpu-ai` | GPU use by project, department and pool | Run:ai and its MCP server |
| `runai-get-workload-health-summary` | `gpu-ai` | Run:ai workload health | Run:ai and its MCP server |
| `red-hat-diagnostics` | `linux` | What to collect for a Red Hat support case | A Red Hat product |
| `red-hat-cve-explainer` | `linux` | A CVE in Red Hat terms | Red Hat CVE pages or its MCP server |
| `red-hat-product-lifecycle` | `linux` | Support phase of a Red Hat product | Access to access.redhat.com |
| `resolution-advisor` | `ansible` | Advice for a classified AAP job error | A classified error |
| `aap-platform-health-check` | `ansible` | AAP health | AAP 2.5 or later, `aap-mcp`, Platform Auditor |
| `aap-pre-upgrade-readiness` | `ansible` | AAP upgrade readiness | Same |
| `aap-supportability-assessment` | `ansible` | AAP supportability | Same |
| `aap-validate-deployment-topology` | `ansible` | AAP topology | Same |
| `aap-effective-access-review` | `ansible` | Access of one AAP user or team | Same |

- Generic Linux, Ansible and GPU troubleshooting needs none of these products. `linux-troubleshooting`, `gpu-kubernetes-troubleshooting` and `ansible-automation-engineer` work without them. The GPU Operator, Dynamo, Run:ai, OpenShift AI and AAP are optional.
- The `aap-*` skills are for Ansible Automation Platform, not for Ansible in general.
- The Run:ai MCP server is not configured here, so the Run:ai skills run only as checklists.
- The `aap-*` skills refer to `../../context/output-format.md`, which is outside the skill and not installed. Agents use their own output format.
- `resolution-advisor` mentions skills that are not installed, such as `job-failure-analyzer`. Its three linked reference files are installed as plain files.

## Not installed

| Skill | Reason |
|---|---|
| `host-fact-inspector` | Reads host variables, which can hold credentials, and depends on skills that were not approved |
| `playbook-executor`, `remediation`, `model-deploy` | Change systems |
| `compute-sanitizer-diagnose-cuda-bugs` | Its signature does not verify against NVIDIA's root certificate |
| Ansible development tools MCP server | Installs and runs tools, without read-only annotations |

## Checks

| Check | When |
|---|---|
| Full commit SHA, and a hash over every file | Install, CI |
| NVIDIA signature over every file, against a pinned root certificate | Install, CI |
| License files unchanged | Install, CI |
| No path traversal, links or special files. Links are followed only if the lock file names the target inside the same archive | Install, CI |
| `SKILL.md` is valid, defines no hooks, runs no command while loading, pre-approves no shell, write or wildcard tools, and has no hidden characters | Install, CI |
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
