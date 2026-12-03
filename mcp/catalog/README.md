# MCP Catalog

Integrations for this repo. Upstream repositories, versions and read-only options were checked on
2026-11-29; recheck before upgrading. Entries were verified against upstream documentation. The
Azure, AKS, Azure DevOps, Linux and AAP servers were started to list their tools, and the limits of the
last two were tested offline. Prometheus and Grafana were called in throwaway
containers. docker-mcp was called against Docker Engine 29.8.2 through its proxy, and the tools of
the Docker docs server and the `mcp/dockerhub` image were listed on 2026-12-03. CloudWatch and CloudTrail were called with
temporary read-only credentials on a test account. No other tool was called against a live account.

| Integration | Publisher | Status | In example config | Entry |
|---|---|---|---|---|
| GitHub | GitHub | Official | Yes, read-only endpoint | [github.md](github.md) |
| AWS | AWS | Official | Yes, read-only proxy | [aws.md](aws.md) |
| AWS CloudWatch and CloudTrail | AWS | Official | [Yes](../configs/aws-monitoring.example.json), one profile, read policy | [aws-cloudwatch.md](aws-cloudwatch.md) |
| Terraform | HashiCorp | Official | Yes, public registry only | [terraform.md](terraform.md) |
| Prometheus | Prometheus project | Official, release candidate | [Yes](../configs/prometheus-mcp.example.json), read tool allowlist | [prometheus.md](prometheus.md) |
| Grafana | Grafana Labs | Official | Yes, writes disabled | [grafana.md](grafana.md) |
| Argo CD | argoproj-labs | Argo community, not core Argo | Yes, read-only mode | [argocd.md](argocd.md) |
| Docker docs, Hub, MCP Gateway | Docker | Official; no engine inspection | [Docs search only](../configs/docker-mcp.example.json) | [docker.md](docker.md) |
| Docker Engine | This repo | Custom, implemented, behind a read-only proxy | [Yes](../configs/docker-mcp.example.json) | [docker-engine.md](docker-engine.md) |
| Cloudflare | Cloudflare | Official | Documentation server only | [cloudflare.md](cloudflare.md) |
| Coolify | coollabs | Official, built in | Yes, `read` token | [coolify.md](coolify.md) |
| Azure | Microsoft | Official | [Yes](../configs/azure-mcp.example.json), read-only allowlist | [azure.md](azure.md) |
| Azure Kubernetes Service | Microsoft | Official | [Yes](../configs/azure-aks-mcp.example.json), read-only components | [azure-aks.md](azure-aks.md) |
| Azure Resource Manager | Microsoft | Official, preview | [Opt-in](../configs/azure-arm-mcp.example.json), read tools | [azure-resource-manager.md](azure-resource-manager.md) |
| Azure Monitor | Microsoft | Official | Through Azure | [azure-monitor.md](azure-monitor.md) |
| Azure DevOps | Microsoft | Official | [Yes](../configs/azure-devops-mcp.example.json), no read-only switch | [azure-devops.md](azure-devops.md) |
| Microsoft Foundry | Microsoft | Official, preview | No | [microsoft-foundry.md](microsoft-foundry.md) |
| Linux | Red Hat (RHEL Lightspeed) | Official | [Yes](../configs/linux-mcp.example.json), fixed read tools with a policy | [linux.md](linux.md) |
| Ansible Automation Platform | Ansible (Red Hat) | Official, technology preview | [Opt-in](../configs/aap-mcp.example.json), read-only toolset | [ansible-automation-platform.md](ansible-automation-platform.md) |
| Kubernetes | This repo | Custom, implemented | Yes | [kubernetes.md](kubernetes.md) |

## Rules for adding an entry

1. Confirm the repository belongs to the vendor. Do not call a community server official.
2. Prefer an official server. Build a custom one only for a named gap.
3. Use every heading that the existing entries use; `scripts/validate_repo.py` checks them.
4. Pin versions in [the example config](../configs/claude-code.example.json) and enable read-only mode.
