# Cloudflare

**Status:** Official. Published by Cloudflare.

## Repository
- https://github.com/cloudflare/mcp (Cloudflare API server, recommended by Cloudflare)
- https://github.com/cloudflare/mcp-server-cloudflare (documentation and product servers)

## Installation
Remote servers, nothing to install.

## Configuration
The example config includes only `cloudflare-docs` (`https://docs.mcp.cloudflare.com/mcp`), which
holds no account data. The API server is `https://mcp.cloudflare.com/mcp`; add it yourself when
needed. Cloudflare has deprecated several product servers, including DNS analytics, audit logs and
observability.

## Authentication
API server: OAuth, or a Cloudflare API token as a bearer token.

## Capabilities
Docs server: documentation search. API server: `docs`, `search`, `execute` and `whoami`; `execute`
runs code that can call any API endpoint the credential allows.

## Permissions
Select only Read permissions during OAuth, or use a token with Read scopes on chosen zones.

## Security
- The API server has no read-only switch that we found. The credential's scopes are the only limit.
- Do not grant DNS, WAF or Workers edit scopes to an investigation session.

## Related agents
None yet.

## Related skills
`cloud-networking`
