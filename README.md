# SRE Agent Forge

Claude Code agents, skills and MCP integrations for SRE and platform work: Kubernetes, Terraform, Argo CD, AWS, Azure, incident response and code review.

- **Agents** run an investigation with a fixed workflow, tool list and output format.
- **Skills** hold the operational knowledge agents and Claude use.
- **MCP servers** give read access to live systems.

Everything is read-only by default. Production changes are proposed, and a human applies them.

```
Agents -> Skills -> MCP tools -> official or custom MCP servers -> your systems
```

Design details are in [docs/architecture.md](docs/architecture.md).

## Quick start

```bash
git clone https://github.com/kubegrind/sre-agent-forge.git
cd sre-agent-forge
claude
```

Describe a problem ("pod is crashlooping on EKS") and the matching skill loads, or name an agent ("use the kubernetes-troubleshooter agent"). This needs no MCP server. On Windows, read the [symlink note](docs/setup.md#windows) first.

To give agents live access, [configure the MCP servers](docs/setup.md#mcp-servers).

## Agents

| Agent | Use it for |
|---|---|
| `kubernetes-troubleshooter` | Workload problems: crashes, scheduling, networking, rollouts |
| `incident-responder` | A production incident, from triage to postmortem |
| `log-triage-agent` | Root-cause hypothesis from logs, metrics and traces |
| `terraform-engineer` | Reviewing or scaffolding Terraform/OpenTofu |
| `security-auditor` | Full security audit of a codebase |
| `azure-sre` | Azure resource health and reliability |
| `azure-kubernetes-troubleshooter` | AKS, from pods to Azure dependencies |
| `azure-infrastructure-engineer` | Azure Terraform and Bicep design and review |
| `azure-cost-optimizer` | Azure spend and savings |
| `azure-security-auditor` | Azure access, exposure and configuration |

## Skills

The full list is in [skills/README.md](skills/README.md).

## MCP integrations

GitHub, AWS, Terraform, Grafana, Argo CD, Docker, Cloudflare, Coolify, Microsoft's Azure, AKS and Azure DevOps servers, and a custom read-only [Kubernetes server](mcp/custom/kubernetes-mcp/README.md). See the [catalog](mcp/catalog/README.md). Azure setup and skills are in [docs/azure.md](docs/azure.md).

## Layout

```
.claude/agents/   Agent definitions
skills/           Skills, one folder each
mcp/              Integration catalog, example config, custom servers
docs/             Architecture, setup, security, contributing, templates
scripts/          Repository validation
```

## Contributing

See [docs/contributing.md](docs/contributing.md) and [docs/security.md](docs/security.md).

Maintained by Muhammad Arslan.

## License

[Apache-2.0](LICENSE)
