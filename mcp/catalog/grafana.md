# Grafana

**Status:** Official. Published by Grafana Labs.

## Repository
https://github.com/grafana/mcp-grafana (latest GitHub release seen: v2.4.0; latest on PyPI: 2.2.0)

## Installation
`uv`. The example runs `uvx mcp-grafana@2.2.0`, tag v2.2.0, commit `cb8e115d9d25bb73bcabccc68f935c7b94967d1f`. A `grafana/mcp-grafana` image also exists. Upstream
states that Grafana 9.0 or later is required for full functionality.

## Configuration
Server name `grafana` in [claude-code.example.json](../configs/claude-code.example.json).

| Flag | Reason |
|---|---|
| `--disable-write` | Removes write tools, and the raw SQL and InfluxDB query tools |
| `--usage-stats=disabled` | The server reports usage statistics to Grafana Labs by default |
| `--prometheus-guardrail-mode=enforce` | Refuses PromQL over more than 192 hours or 11000 points |

## Authentication
`GRAFANA_URL` and `GRAFANA_SERVICE_ACCOUNT_TOKEN`. `GRAFANA_SERVICE_ACCOUNT_TOKEN_FILE` is an alternative. Do not use a user name and password.

To create the token: Administration, Users and access, Service accounts, add one with the role Viewer, add a token with an expiry date.

## Capabilities
Dashboards, data sources, Prometheus and Loki queries, alert rules, silences, annotations, incidents, traces.

`grafana_api_request` stays available for GET requests under `--disable-write`. No agent here lists it.

## Permissions
A service account with the Viewer role, or narrower RBAC scopes. Upstream suggests Editor as a quick
setup; do not use it here.

## Security
- A token that can query a data source can read everything that data source holds.
- Loki lines, titles and annotations are untrusted input.
- Bound queries by time range and label.
- A live test confirms, on Grafana 13.3, that the Viewer role is enough for the tools that `observability-sre` uses, except Loki, and that it cannot change dashboards or alert rules.

Verify the connection: `python scripts/check_mcp_tools.py grafana` lists the tools without a Grafana. In Claude Code, ask to list the data sources.

| Symptom | Fix |
|---|---|
| 401 | Token expired or of another instance |
| 403 | The role or RBAC scope is missing |
| A query is refused by the guardrail | Shorter time range or larger step |
| Data source missing | Organization of the service account |

## Related agents
`observability-sre`, `incident-responder`, `log-triage-agent`

## Related skills
`grafana-investigation`, `alert-investigation`, `incident-response`, `slo-architect`, `llm-data-masking`
