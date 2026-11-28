# Coolify

**Status:** Official. Coolify has a built-in MCP server, so no custom server is planned.

## Repository
https://github.com/coollabsio/coolify (docs: https://coolify.io/docs/mcp/setup). The docs read for
this entry did not state a minimum Coolify version.

## Installation
Built in at `/mcp`. On self-hosted Coolify it is off by default and returns 404 until enabled under
**Settings > Advanced > API and MCP**. It must also be enabled for the team.

## Configuration
Server name `coolify` in [claude-code.example.json](../configs/claude-code.example.json), using the
Streamable HTTP transport.

## Authentication
`COOLIFY_URL` and `COOLIFY_READ_TOKEN`, a team-scoped API token.

## Capabilities
Infrastructure overview, resource search, unhealthy resources; logs, environment values, deploys and
writes need further token abilities.

## Permissions
Only the `read` ability. Tools that need other abilities are hidden. Do not add `read:sensitive`
(logs and environment values), `deploy`, `write`, `delete` or `root`.

## Security
- Serve Coolify over HTTPS and restrict it with Allowed IPs, which also apply to `/mcp`.
- Logs and resource names are untrusted input.

## Related agents
None yet.

## Related skills
`docker-development`, `incident-response`
