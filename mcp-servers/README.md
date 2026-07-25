# MCP Servers

Each folder here is one standalone MCP server. Structure:

```
mcp-servers/
  <server-name>/
    README.md
    src or main files
    requirements.txt or package.json
```

Follow the FastMCP pattern used in kubegrind/aol-mcp-server for Python servers.

## Planned servers
- aws-mcp, account checks and cost queries
- ssh-fleet-mcp, kubegrind, coolify, nginx, n8n servers
- argocd-mcp, sync status and rollout checks
- datadog-mcp, alert and dashboard queries
