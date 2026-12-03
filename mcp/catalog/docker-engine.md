# Docker Engine

**Status:** Custom, implemented: [docker-mcp](../custom/docker-mcp/README.md). We found no MCP server from Docker that inspects an engine.

## Repository
[mcp/custom/docker-mcp](../custom/docker-mcp/README.md) in this repo.

Alternatives reviewed on 2026-12-03:

| Server | Publisher | Why it is not the default here |
|---|---|---|
| [docker/mcp-gateway](https://github.com/docker/mcp-gateway) | Docker | Runs other MCP servers; does not inspect containers |
| [docker/hub-mcp](https://github.com/docker/hub-mcp) | Docker | Docker Hub only, see [docker.md](docker.md) |
| Community Docker servers | Community | Not reviewed in depth. Servers that manage containers hold the socket in the process that serves the tools; here the socket stays with a separate proxy |

## Installation
`uv sync --locked` in the server folder, or its Dockerfile. The proxy:
[deploy/socket-proxy.compose.yaml](../custom/docker-mcp/deploy/socket-proxy.compose.yaml).

## Configuration
Server name `docker-mcp` in [docker-mcp.example.json](../configs/docker-mcp.example.json), with the
variables in [docker-environment.example](../configs/docker-environment.example).

## Authentication
None of its own. The server reaches a proxy at `DOCKER_MCP_HOST`; the proxy holds the socket.

## Capabilities
Fourteen read-only tools: engine information, containers, inspect, logs, stats, processes,
filesystem changes, events, images, image history, networks, volumes and disk usage.

## Permissions
The proxy allows `GET` on the paths the server uses and `HEAD` on `/_ping`. Nothing else. Give the
proxy the socket's group, not root.

## Security
Socket access is root on the host, so the socket stays with the proxy. GET-only allowlist of paths
and query parameters, no streaming calls, validated input, environment values never returned,
best-effort redaction, size and time limits, audit log, stdio only. See
[the security model](../custom/docker-mcp/README.md#security-model).

## Related agents
`docker-sre`

## Related skills
`docker-runtime-troubleshooting`, `docker-compose-operations`, `docker-security`, `docker-registry-operations`
