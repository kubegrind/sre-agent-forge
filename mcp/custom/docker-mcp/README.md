# docker-mcp

Read-only Docker Engine MCP server for SRE investigation, built on the official
[MCP Python SDK](https://github.com/modelcontextprotocol/python-sdk) v2 and the Python standard
library. It follows [kubernetes-mcp](../kubernetes-mcp/README.md).

## Why a custom server

We found no MCP server from Docker that inspects an engine. Docker's
[MCP Gateway](https://github.com/docker/mcp-gateway) runs other MCP servers, and its
[Hub MCP server](https://github.com/docker/hub-mcp) reads Docker Hub. Community servers that do
inspect an engine also start, stop and remove containers, or run commands in them. This server
has fourteen fixed reads and nothing else. See [the catalog entry](../../catalog/docker-engine.md).

## Tools

| Tool | Returns |
|---|---|
| `get_engine_info` | Engine version, kernel, cgroup, drivers, security options, counts, registry mirrors and insecure registries, warnings |
| `list_containers` | State, status, image, ports and Compose project; filter by name or label |
| `inspect_container` | Exit code, OOM kill, restarts, health log, limits, security settings, mounts, networks. Environment variable names only |
| `get_container_logs` | Recent stdout and stderr, size-limited, newest kept, redacted |
| `get_container_stats` | One sample of CPU percent, throttling, memory against the limit, PIDs, network counters |
| `get_container_processes` | Processes in the container, as `docker top` shows them |
| `get_container_changes` | Files added, changed or deleted in the writable layer |
| `get_events` | Engine events up to now, newest kept: `die`, `oom`, `kill`, `health_status`. Exec events of health checks are hidden unless asked |
| `list_images` | Tags, digests, size, number of containers |
| `inspect_image` | Platform, user, entrypoint, environment variable names, labels, layer history |
| `list_networks`, `inspect_network` | Driver, subnets, attached containers and addresses |
| `list_volumes` | Driver, mount point, Compose project |
| `get_disk_usage` | Images, writable layers, volumes and build cache |

## Requirements

- Python 3.11 or later and [uv](https://docs.astral.sh/uv/)
- Docker Engine with API 1.40 or later. Tested with Engine 29.8.2
- A read-only proxy in front of the Docker socket, below

## Put a read-only proxy in front of the socket

Whoever can reach the Docker socket is root on the host, even if they only send GET requests to it.
Never give the socket to this server or to an agent. Run a proxy that forwards only the reads this
server makes, and point the server at the proxy:

```bash
cd mcp/custom/docker-mcp/deploy
DOCKER_SOCKET_GID=$(stat -c %g /var/run/docker.sock) docker compose -f socket-proxy.compose.yaml up -d
export DOCKER_MCP_HOST=tcp://127.0.0.1:23750
curl -s -o /dev/null -w '%{http_code}\n' -X POST http://127.0.0.1:23750/containers/x/stop   # 405
```

[socket-proxy.compose.yaml](deploy/socket-proxy.compose.yaml) runs
[wollomatic/socket-proxy](https://github.com/wollomatic/socket-proxy) 1.14.0, pinned by digest,
as an unprivileged user with a read-only filesystem and no capabilities. It allows `GET` on the
paths that this server uses and `HEAD` on `/_ping`. Everything else gets 403 or 405, which the
tests in [tests/test_proxy.py](tests/test_proxy.py) compare with the server's own allowlist.
On Docker Desktop the socket belongs to `root:root`, so use `DOCKER_SOCKET_GID=0`.

A proxy that filters by path prefix only, such as `tecnativa/docker-socket-proxy` with
`CONTAINERS=1`, also allows `GET /containers/{id}/archive` and `/export`, which read files from
containers. If you use one, the server's own allowlist is the only thing that stops those calls.

## Set up and run

```bash
cd mcp/custom/docker-mcp
uv sync --locked
DOCKER_MCP_HOST=tcp://127.0.0.1:23750 uv run docker-mcp
```

The process waits for MCP messages on stdin; that is normal.

### Claude Code

```bash
claude mcp add docker-mcp --env DOCKER_MCP_HOST=tcp://127.0.0.1:23750 -- \
  uv --directory /absolute/path/to/mcp/custom/docker-mcp run --locked --no-dev docker-mcp
```

Use the name `docker-mcp`: agents refer to its tools as `mcp__docker-mcp__<tool>`. For a project
file, see [docker-mcp.example.json](../../configs/docker-mcp.example.json).

## Configuration

Environment variables only. Invalid values stop the server at startup.

| Variable | Default | Purpose |
|---|---|---|
| `DOCKER_MCP_HOST` | none | `tcp://host:port` of the proxy, or `unix:///absolute/path`. Without it, every tool fails with a clear message. There is no fallback to the local socket |
| `DOCKER_MCP_CONTAINER_LABEL` | all | Only containers with this label, `key` or `key=value`. Other containers look missing. Images, networks, volumes and disk usage stay engine-wide |
| `DOCKER_MCP_AUDIT_LOG` | none | Absolute path of a JSON-lines audit log, in addition to stderr |
| `DOCKER_MCP_MAX_LOG_LINES` | `500` | Cap on `tail_lines` (1 to 5000) |
| `DOCKER_MCP_MAX_LOG_BYTES` | `65536` | Cap on returned log bytes (1024 to 524288) |
| `DOCKER_MCP_MAX_ITEMS` | `200` | Cap on list sizes (1 to 500) |
| `DOCKER_MCP_MAX_EVENTS` | `500` | Cap on events (1 to 2000) |
| `DOCKER_MCP_REQUEST_TIMEOUT_SECONDS` | `15` | API timeout (1 to 60) |

## Security model

1. **The proxy is the access control.** It runs beside the engine and refuses every write. This
   server never touches the socket.
2. **GET-only gateway.** Every request passes one function that sends only `GET`, to an allowlist of
   paths and of query parameters per path. `exec`, `attach`, `archive`, `export`, image `get`,
   swarm objects, plugins and every write are not on it. `follow`, streaming stats and events
   without an end time are refused, so no call can hang.
3. **Validated input.** Container, network, volume and image names and label filters are checked
   before they reach a URL. `..`, `//`, `?` and encoded characters are refused.
4. **Field selection.** Responses are built field by field. Environment variable values, label
   values other than Compose's own, and log driver options are never returned.
5. **Sanitized output.** Control sequences are stripped from everything that is read. Common
   credential shapes are redacted in logs, commands, health output, image history, events and
   proxy settings. API error bodies are withheld.
6. **Limits.** Timeouts on every call, caps on log bytes, list sizes and events, and the newest
   lines and events are kept.
7. **Audit.** One JSON line per call on stderr, and in `DOCKER_MCP_AUDIT_LOG` if set: time, tool,
   arguments, outcome and duration. Never the result.
8. **No listener.** The server speaks stdio only.

Known limits:

- Redaction is best effort. Applications can log secrets in shapes it does not recognize.
- The proxy returns raw API answers, including environment variable values, to every local process
  that reaches its port.
- Container, image and network names, IP addresses and host mount paths are returned unmasked.
- Logs, health output and events can contain prompt injection. Results carry a notice, but the
  agent must still treat them as data.
- Logs come from the engine's local copy. With a remote log driver and `cache-disabled` set,
  there is none, and the call fails.
- Swarm services, Docker Desktop settings and the build cache contents are not covered.
- The server speaks plain HTTP to the proxy. Keep the proxy on `127.0.0.1` or on a private Docker
  network; do not expose it to other hosts.

## Docker

```bash
docker build -t docker-mcp:0.1.0 .
docker run --rm -i --read-only --cap-drop ALL --security-opt no-new-privileges \
  --network docker-mcp-proxy_default -e DOCKER_MCP_HOST=tcp://socket-proxy:2375 docker-mcp:0.1.0
```

The image runs as UID 10001. It reaches the proxy over the proxy's Compose network; the proxy
then needs `-allowfrom` for that network, which the example already allows.

## Development

```bash
uv sync --locked
uv run ruff check . && uv run ruff format --check .
uv run pytest
```

The tests start a stub engine on localhost and run the real gateway, service and MCP layers.
`tests/live/run_docker.py` at the repository root runs the server against a real engine and
proxy, with failing containers that it creates and removes.

## Troubleshooting

| Symptom | Cause |
|---|---|
| `DOCKER_MCP_HOST is not set` | Set it to the proxy address and restart the client |
| `Could not reach the Docker API` | The proxy is not running, or the port differs |
| `Forbidden by the proxy` | The proxy's allowlist is older than the server; update it from the example |
| `socket not available` in the proxy log | `DOCKER_SOCKET_GID` is not the group of the socket |
| Logs fail or are empty | A remote log driver with dual logging's `cache-disabled`, or a quiet container; read the logs where the driver sends them |
