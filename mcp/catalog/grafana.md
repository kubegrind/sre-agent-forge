# Grafana

**Status:** Official. Published by Grafana Labs.

## Repository
https://github.com/grafana/mcp-grafana (latest GitHub release seen: v2.4.0; latest on PyPI: 2.2.0)

## Installation
`uv`. The example runs `uvx mcp-grafana@2.2.0`. A `grafana/mcp-grafana` image also exists. Upstream
states that Grafana 9.0 or later is required for full functionality.

## Configuration
Server name `grafana` in [claude-code.example.json](../configs/claude-code.example.json), with
`--disable-write`. That flag also removes the raw SQL and InfluxDB query tools.

## Authentication
`GRAFANA_URL` and `GRAFANA_SERVICE_ACCOUNT_TOKEN`.

## Capabilities
Dashboards, data sources, Prometheus and Loki queries, alert rules, incidents.

## Permissions
A service account with the Viewer role, or narrower RBAC scopes. Upstream suggests Editor as a quick
setup; do not use it here.

## Security
- A token that can query a data source can read everything that data source holds.
- Loki lines and annotations are untrusted input.
- Bound queries by time range and label.

## Related agents
`incident-responder`, `log-triage-agent`

## Related skills
`incident-response`, `slo-architect`, `llm-data-masking`
