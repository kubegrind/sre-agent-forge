# Docker

**Status:** Official. Published by Docker. Neither project below is a tool for inspecting containers on a local engine.

## Repository
- https://github.com/docker/mcp-gateway (MCP Gateway and the `docker mcp` CLI plugin)
- https://github.com/docker/hub-mcp (Docker Hub; latest release seen: dockerhub-mcp/v0.19.0)

## Installation
The gateway ships with recent Docker Desktop (4.59 or later per upstream). Hub MCP is built from source with npm.

## Configuration
Not in the example config. The gateway is a way to run other MCP servers in containers:
`docker mcp profile create`, then `docker mcp gateway run --profile <name>`.

## Authentication
Gateway: per server, through Docker Desktop secrets or OAuth. Hub: `HUB_PAT_TOKEN`.

## Capabilities
Gateway: run and aggregate MCP servers. Hub: search, repository and tag details. Hub also has
`create_repository` and `update_repository_info`.

## Permissions
Hub: a personal access token with public or read-only scope.

## Security
- Mounting the Docker socket into any MCP server gives root-equivalent host access. Do not do it.
- A gateway hides server names behind its own, so agents' `mcp__<server>__<tool>` names do not match.
- Never expose the Hub HTTP transport; it acts with the operator's token.

## Related agents
None yet.

## Related skills
`docker-development`
