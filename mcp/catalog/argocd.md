# Argo CD

**Status:** Community server in the `argoproj-labs` organization, formerly `akuity/argocd-mcp`. It is not part of core Argo CD. It covers the need, so no custom server is planned.

## Repository
https://github.com/argoproj-labs/mcp-for-argocd (latest release seen: v0.9.0; npm package `argocd-mcp`)

## Installation
Node.js. The example runs `npx -y argocd-mcp@0.9.0 stdio`.

## Configuration
Server name `argocd` in [claude-code.example.json](../configs/claude-code.example.json).
`MCP_READ_ONLY=true` removes the create, update, delete, sync and resource-action tools.

## Authentication
`ARGOCD_BASE_URL` and `ARGOCD_API_TOKEN`.

## Capabilities
Applications, sync and health state, resource trees, events, workload logs.

## Permissions
A dedicated Argo CD account with `get` on selected projects and applications. Add `logs, get` only if needed.

## Security
- Managed resources can include manifests. Agents here list only status and event tools.
- Keep TLS verification on, and use stdio rather than the HTTP transport.

## Related agents
`kubernetes-troubleshooter`, `incident-responder`

## Related skills
`argo-rollout-strategy`
