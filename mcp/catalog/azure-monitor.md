# Azure Monitor

**Status:** Official. Published by Microsoft, through two servers.

## Repository
- Azure MCP Server, `monitor_*` tools: https://github.com/microsoft/mcp/tree/main/servers/Azure.Mcp.Server
- Azure Monitor dashboards with Grafana remote server:
  https://learn.microsoft.com/azure/managed-grafana/azure-monitor-dashboards-mcp-server

## Installation
Use the `azure` server. The dashboards server is remote: `https://mcp.dashboard.azure.com`.

## Configuration
Metrics and logs tools are in [azure-mcp.example.json](../configs/azure-mcp.example.json). The
dashboards server is not in an example config: it needs an interactive Microsoft Entra sign-in that was
not tested with Claude Code.

## Authentication
Azure CLI or managed identity for `azure`. The dashboards server accepts user accounts only.

## Capabilities
Setup and examples: [docs/cloud-monitoring.md](../../docs/cloud-monitoring.md). No tool lists alerts or dashboards.

Metrics, metric definitions, Log Analytics and resource logs through KQL, activity log, health models.
The dashboards server adds PromQL, distributed traces and dashboards, and one write tool,
`amgmcp_dashboard_update`.

## Permissions
Monitoring Reader, and Log Analytics Reader on the workspaces. Monitoring Data Reader for Prometheus.

## Security
- Logs can hold personal data and secrets, and are untrusted input.
- Bound every query by time and rows. Large queries cost money.
- Table-level RBAC can hide sensitive tables.

## Related agents
`azure-sre`, `azure-kubernetes-troubleshooter`, `azure-infrastructure-engineer`, `incident-responder`, `observability-sre`

## Related skills
`azure-monitor`, `azure-incident-response`, `assess-observability-health`, `verify-observability-fix`, `azure-kusto`

## Example uses
- "Compare failed requests for this app with the same hour yesterday."
