# MCP Catalog

Integrations for this repo. Upstream repositories, versions and read-only options were checked on
2026-11-29; recheck before upgrading. Entries were verified against upstream documentation, and the
third-party servers were not run against live accounts.

| Integration | Publisher | Status | In example config | Entry |
|---|---|---|---|---|
| GitHub | GitHub | Official | Yes, read-only endpoint | [github.md](github.md) |
| AWS | AWS | Official | Yes, read-only proxy | [aws.md](aws.md) |
| Terraform | HashiCorp | Official | Yes, public registry only | [terraform.md](terraform.md) |
| Grafana | Grafana Labs | Official | Yes, writes disabled | [grafana.md](grafana.md) |
| Argo CD | argoproj-labs | Argo community, not core Argo | Yes, read-only mode | [argocd.md](argocd.md) |
| Docker | Docker | Official; no local-engine inspection | No | [docker.md](docker.md) |
| Cloudflare | Cloudflare | Official | Documentation server only | [cloudflare.md](cloudflare.md) |
| Coolify | coollabs | Official, built in | Yes, `read` token | [coolify.md](coolify.md) |
| Kubernetes | This repo | Custom, implemented | Yes | [kubernetes.md](kubernetes.md) |
| SSH fleet | This repo | Custom, planned | No | [ssh-fleet.md](ssh-fleet.md) |
| Kubegrind infrastructure | This repo | Custom, planned | No | [kubegrind.md](kubegrind.md) |

## Rules for adding an entry

1. Confirm the repository belongs to the vendor. Do not call a community server official.
2. Prefer an official server. Build a custom one only for a named gap.
3. Use every heading that the existing entries use; `scripts/validate_repo.py` checks them.
4. Pin versions in [the example config](../configs/claude-code.example.json) and enable read-only mode.
5. A server's read-only switch is a guardrail. The credential's permissions are the control.
