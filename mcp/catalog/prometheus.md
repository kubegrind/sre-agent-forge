# Prometheus

**Status:** Official, release candidate. Published by the Prometheus project.

## Repository
https://github.com/prometheus/prometheus-mcp, release v0.19.0-rc.0, commit `7c35348e536816c4b793366b0268825dc66b05b1` (Apache-2.0). It is the first release under the Prometheus organization. Releases up to v0.18.0 have another binary name, other variables and no runbooks.

## Installation
Download the archive for your system from the [release](https://github.com/prometheus/prometheus-mcp/releases/tag/v0.19.0-rc.0) and compare its hash with this one:

```bash
curl -fsSLO https://github.com/prometheus/prometheus-mcp/releases/download/v0.19.0-rc.0/prometheus-mcp-0.19.0-rc.0.linux-amd64.tar.gz
echo "3a0e5aae0c74cb61dc5bc73d3c525e97523792488be932dcd3b07acec4084138  prometheus-mcp-0.19.0-rc.0.linux-amd64.tar.gz" | sha256sum --check
tar -xzf prometheus-mcp-0.19.0-rc.0.linux-amd64.tar.gz
```

Windows, `windows-amd64.tar.gz`: `c1558c7ee886a9621c66b41f49be76dbec6bc82db99efae6bd6baff230c645b6`. Other systems: `sha256sums.txt` of the release. No signature or build attestation is published.

## Configuration
Server name `prometheus` in [prometheus-mcp.example.json](../configs/prometheus-mcp.example.json).

| Variable | Meaning |
|---|---|
| `PROMETHEUS_MCP_PATH` | Absolute path of the binary |
| `PROMETHEUS_URL` | Base address, without credentials. Passed on as `PROMETHEUS_MCP_PROMETHEUS_URL` |
| `PROMETHEUS_MCP_HTTP_CONFIG` | Optional: absolute path of an [http_config](https://prometheus.io/docs/prometheus/latest/configuration/configuration/#http_config) file |

| Flag | Reason |
|---|---|
| `--mcp.tools=...` | Allowlist. Without it, `quit` and `reload` are exposed |
| `--no-dangerous.enable-tsdb-admin-tools` | Wins over the variable of the same name |
| `--web.listen-address=127.0.0.1:0` | By default, the server also listens on port 8080 of all interfaces, with stdio too. This release cannot turn that off |
| `--no-docs.auto-update` | No downloads while running |
| `--prometheus.timeout=30s`, `--prometheus.truncation-limit=500` | Limits. A call can raise the line limit |

For Thanos, add `--prometheus.backend=thanos`. It was not tested here.

## Authentication
In the `http_config` file, for example:

```yaml
basic_auth:
  username: reader
  password_file: /absolute/path/to/password
```

`authorization` with `credentials_file` works in the same way. The server exits if the file is invalid. Keep it outside repositories.

## Capabilities
| Tools | State |
|---|---|
| `query`, `range_query`, `series`, `label_names`, `label_values`, `metric_metadata` | Core, used by `observability-sre` |
| `docs_list`, `docs_read`, `docs_search`, `runbooks_list`, `runbooks_read` | Core, always loaded, not used. The runbooks are installed as [skills](../../docs/upstream-skills.md) |
| `list_alerts`, `list_rules`, `list_targets`, `targets_metadata`, `tsdb_stats`, `alertmanagers`, `exemplar_query`, `build_info`, `runtime_info`, `healthy`, `ready` | Enabled, used |
| `config`, `flags`, `wal_replay_status` | Not enabled. The configuration can show internal addresses |
| `quit`, `reload`, `delete_series`, `clean_tombstones`, `snapshot` | Not enabled |

## Permissions
Prometheus has no read-only role. Use an account of a reverse proxy that allows only `/api/v1/` queries and `/-/healthy`, `/-/ready`. Keep `--web.enable-lifecycle` and `--web.enable-admin-api` off in Prometheus unless you need them.

## Security
- The allowlist is enforced by the server. A live test confirms it against a Prometheus whose lifecycle and admin APIs are on.
- Anyone with this account can read every metric.
- Labels and annotations are untrusted input and can hold personal data.

Verify the connection: `python scripts/check_mcp_tools.py prometheus` lists the tools without a Prometheus. In Claude Code, ask for the Prometheus build information.

| Symptom | Fix |
|---|---|
| Server missing in `/mcp` | Check `PROMETHEUS_MCP_PATH` and run the command by hand |
| `ParseBool: parsing ...: invalid syntax` | The server reads every flag from a `PROMETHEUS_MCP_*` variable. Unset yours, for example `PROMETHEUS_MCP_VERSION` |
| `connect: connection refused` | `PROMETHEUS_URL`, network, proxy |
| 401 or 403 | The `http_config` file and the account |
| Empty results | Time range, labels, stale series, or another tenant |
| Output is cut | Narrow the query. The limit is 500 lines |

## Related agents
`observability-sre`

## Related skills
`host-metrics`, `kubernetes-metrics`, `latency-investigation`, `alert-investigation`, `incident-metrics-correlation`, `check-system-health`, `promql`
