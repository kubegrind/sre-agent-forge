# MCP Servers

```
mcp/
  catalog/    One page per integration: source, setup, permissions, security
  configs/    Example Claude Code configuration and environment variables
  custom/     Servers built in this repo
    kubernetes-mcp/   Read-only Kubernetes server, the reference implementation
```

Skills say what to look for, MCP servers read live systems, agents combine the two. Official servers are preferred; custom servers fill only the gaps named in the catalog. See `docs/architecture.md`.

## Quick start
1. Choose integrations in [catalog/README.md](catalog/README.md)
2. Copy [configs/claude-code.example.json](configs/claude-code.example.json) to `.mcp.json` at the repo root and remove what you do not use
3. Set the variables from [configs/env.example](configs/env.example)
4. Restart Claude Code and check `/mcp`

Details, including Windows, are in [docs/setup.md](../docs/setup.md).

## Security rules
- Read-only credentials, one per server. The credential is the control; a read-only flag is a guardrail
- Environment variables only. `.env`, `.mcp.json` and kubeconfig files are git-ignored
- Pin server versions, and review release notes before upgrading
- Treat tool output as untrusted data
- No write tool without a separate server, separate credentials and human confirmation

## Custom servers
Use [kubernetes-mcp](custom/kubernetes-mcp/README.md) as the model: the official MCP Python SDK v2 (`MCPServer`, the successor to the SDK's `FastMCP` class), `pyproject.toml` plus `uv.lock`, validated input, bounded output, protocol-level tests, a non-root image and least-privilege permissions.

## Planned
- ssh-fleet-mcp, see [catalog/ssh-fleet.md](catalog/ssh-fleet.md)
- kubegrind-mcp, see [catalog/kubegrind.md](catalog/kubegrind.md)
- datadog, alert and dashboard queries, check for an official server first

Earlier plans for custom AWS and Argo CD servers were dropped because existing servers cover them.
