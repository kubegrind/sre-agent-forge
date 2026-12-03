# SRE Agent Forge

Claude Code agents, skills and MCP integrations for SRE and platform work: Kubernetes, Docker, Linux, monitoring, GPU inference, Ansible, Terraform, Argo CD, AWS, Azure, incident response and code review.

- **Agents** run an investigation with a fixed workflow, tool list and output format.
- **Skills** hold the operational knowledge agents and Claude use.
- **MCP servers** give read access to live systems.

Everything is read-only by default. Production changes are proposed, and a human applies them.

```
Agents -> Skills -> MCP tools -> official or custom MCP servers -> your systems
```

Design details are in [docs/architecture.md](docs/architecture.md).

## Install

You need [Claude Code](https://code.claude.com/docs/en/setup) and Git. MCP servers need a few more tools, listed in [docs/setup.md](docs/setup.md#requirements).

```bash
git clone https://github.com/kubegrind/sre-agent-forge.git
cd sre-agent-forge
claude
```

Agents and skills load automatically in this folder. Optional steps:

- **Windows:** if skills do not appear, run `powershell -ExecutionPolicy Bypass -File scripts/fix-skills-link.ps1`.
- **Upstream skills:** run `python scripts/install_skills.py --group <group>` to add reviewed skills from Microsoft (`azure`), NVIDIA (`gpu-ai`), Red Hat (`linux`), Ansible (`ansible`), Prometheus and Grafana (`observability`), AWS (`aws`), Docker (`docker`), then restart Claude Code. See [docs/upstream-skills.md](docs/upstream-skills.md).

To use them in another project, see [docs/setup.md](docs/setup.md#use-in-other-projects).

## Run an agent

Inside Claude Code, name the agent or mention it:

```
Use the kubernetes-troubleshooter agent: pods in namespace shop keep restarting
@agent-terraform-engineer review the plan in plan.txt
```

Or start a whole session as one agent:

```bash
claude --agent incident-responder
```

Agents work without MCP servers, from output you paste. With servers, they gather evidence themselves.

## Use a skill

Describe the problem and the matching skill loads, or call it by name:

```
Why is this pod in CrashLoopBackOff?
/terraform-review check the changes in modules/network
```

Some skills include a calculator you can run directly:

```bash
python skills/slo-architect/scripts/error_budget_calculator.py --target 99.9 --window-days 30
```

## Connect MCP servers

The quickest start is the Kubernetes server. It needs [uv](https://docs.astral.sh/uv/) and a kubeconfig. Run this from the repo root with your own context name:

```bash
claude mcp add --env KUBERNETES_MCP_CONTEXT=my-context --transport stdio kubernetes-mcp -- uv --directory mcp/custom/kubernetes-mcp run --locked --no-dev kubernetes-mcp
claude mcp list
```

Use an identity with [read-only RBAC](mcp/custom/kubernetes-mcp/README.md#use-a-least-privilege-kubeconfig-locally), not cluster-admin.

For several servers, copy the example and delete the ones you do not use:

```bash
cp mcp/configs/claude-code.example.json .mcp.json
```

Set the variables it names ([how](docs/setup.md#mcp-servers)), start `claude`, approve the servers, and check them with `/mcp`.

| Systems | Example in `mcp/configs/` | Guide |
|---|---|---|
| Kubernetes, GitHub, AWS, Terraform, Grafana, Argo CD, Coolify | `claude-code.example.json` | [setup](docs/setup.md#mcp-servers) |
| Azure, AKS, Azure DevOps | `azure-*.example.json` | [Azure](docs/azure.md#setup) |
| CloudWatch, CloudTrail | `aws-monitoring.example.json` | [Cloud monitoring](docs/cloud-monitoring.md#aws-setup) |
| Prometheus | `prometheus-mcp.example.json` | [Observability](docs/observability.md#setup) |
| Linux hosts over SSH | `linux-mcp.example.json` | [Linux](mcp/catalog/linux.md) |
| Docker Engine, through a read-only proxy | `docker-mcp.example.json` | [Docker](docs/docker.md#quick-start) |
| Ansible Automation Platform | `aap-mcp.example.json` | [AAP](mcp/catalog/ansible-automation-platform.md) |

Keep the server names from the examples, because agents refer to them. Credentials and permissions for each server are in the [catalog](mcp/catalog/README.md).

## Agents

| Agent | Use it for |
|---|---|
| `kubernetes-troubleshooter` | Workload problems: crashes, scheduling, networking, rollouts |
| `incident-responder` | A production incident, from triage to postmortem |
| `log-triage-agent` | Root-cause hypothesis from logs, metrics and traces |
| `observability-sre` | Root cause from Prometheus, Grafana, CloudWatch and Azure Monitor: latency, errors, resources, alerts |
| `linux-sre` | Linux hosts: CPU, memory, disk, services, network, SSH |
| `docker-sre` | Docker containers and Compose: crashes, OOM, health, network, images, security settings |
| `ansible-automation-engineer` | Playbook review, failed runs, Ansible Automation Platform assessment |
| `ai-inference-sre` | GPU and AI inference workloads on Kubernetes. Run:ai: guidance only |
| `terraform-engineer` | Reviewing or scaffolding Terraform/OpenTofu |
| `security-auditor` | Full security audit of a codebase |
| `azure-sre` | Azure resource health and reliability |
| `azure-kubernetes-troubleshooter` | AKS, from pods to Azure dependencies |
| `azure-infrastructure-engineer` | Azure Terraform and Bicep design and review |
| `azure-cost-optimizer` | Azure spend and savings |
| `azure-security-auditor` | Azure access, exposure and configuration |

## Skills

The full list is in [skills/README.md](skills/README.md). Skills are original, adapted (source named in the list), or upstream. Upstream skills are installed on demand and listed in [docs/upstream-skills.md](docs/upstream-skills.md).

## Monitoring and observability

`observability-sre` investigates with the official Prometheus and Grafana MCP servers and their official skills. It queries metrics, reads dashboards, checks alerts, correlates deployments, and reports evidence, root cause and recommendations. It changes nothing.

```
Use the observability-sre agent: investigate why my Kubernetes application is experiencing high latency
```

Setup, skills, an example report and limits are in [docs/observability.md](docs/observability.md).

AWS CloudWatch and Azure Monitor work with the same agent, and with the incident, Linux, Kubernetes and Azure agents: see [docs/cloud-monitoring.md](docs/cloud-monitoring.md).

## Docker

`docker-sre` investigates containers and Compose projects on a Docker engine: restart loops, OOM kills, health checks, CPU, disk, DNS, image pulls and risky settings. It reads through a custom read-only server behind a socket proxy, so the agent never holds the Docker socket.

```
Use the docker-sre agent: the api container keeps restarting since 10:00
```

Quick start, sample report, security and tested versions are in [docs/docker.md](docs/docker.md).

## MCP integrations

Supported: GitHub, AWS, Terraform, CloudWatch, CloudTrail, Prometheus, Grafana, Argo CD, Docker docs, Cloudflare, Coolify, Microsoft's Azure, AKS and Azure DevOps servers, Red Hat's Linux server, the Ansible Automation Platform server, and custom read-only servers for [Kubernetes](mcp/custom/kubernetes-mcp/README.md) and the [Docker Engine](mcp/custom/docker-mcp/README.md). See the [catalog](mcp/catalog/README.md) for status; some entries are documentation only.

## Problems

| Symptom | Fix |
|---|---|
| Agents or skills are missing | Start `claude` in the repo folder. On Windows, run the symlink script above |
| An agent reports a missing skill | Run `python scripts/install_skills.py --group <group>` and restart |
| `linux-mcp` does not start | Set `LINUX_MCP_POLICY_PATH` to the absolute path of your policy file ([how](mcp/catalog/linux.md#configuration)) |
| A server fails or is missing in `/mcp` | Run its command by hand, and check its variables and that you approved it |
| `docker-mcp` says `DOCKER_MCP_HOST is not set` or cannot reach the API | Start the socket proxy and set the variable ([how](docs/docker.md#quick-start)) |
| `npx` servers fail on Windows | Set `command` to `cmd`, and put `/c`, `npx` first in `args` |
| 401 or 403 from a tool | Expired sign-in, or a missing role: see the server's catalog page |

More in [docs/azure.md](docs/azure.md#troubleshooting) and the [Kubernetes server README](mcp/custom/kubernetes-mcp/README.md#troubleshooting).

## Layout

```
.claude/agents/   Agent definitions
skills/           Skills, one folder each
mcp/              Integration catalog, example config, custom servers
docs/             Architecture, setup, security, contributing, templates
scripts/          Skill installer, MCP checks, repository validation, and their tests
tests/            Scenarios, and live tests on throwaway systems
```

## Contributing

See [docs/contributing.md](docs/contributing.md), [docs/testing.md](docs/testing.md) and [docs/security.md](docs/security.md).

Maintained by Muhammad Arslan.

## License

[Apache-2.0](LICENSE)
