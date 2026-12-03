# Docker

**Status:** Official, published by Docker. The docs server is in the example config. The Hub server and the MCP Gateway are documented here and not configured. None of them inspects a Docker engine: that is the custom [docker-mcp](docker-engine.md).

## Repository
- Docker docs search: `https://ai-backend-service.docker.com/mcp`, described in Docker's official `docker-docs` skill ([docker/skills](https://github.com/docker/skills))
- [docker/hub-mcp](https://github.com/docker/hub-mcp), Docker Hub. Latest release seen: `dockerhub-mcp/v0.19.0`, 2026-10-14
- [docker/mcp-gateway](https://github.com/docker/mcp-gateway), the MCP Gateway and the `docker mcp` CLI plugin. Latest release seen: v0.44.3

## Installation
- Docs search: nothing to install, a remote server.
- Hub: built from source with npm, or the image `mcp/dockerhub`, which has only a `latest` tag. The image checked on 2026-12-03 (`sha256:76454af4edfd…`) was built on 2026-06-24, from revision `ad806e2`, older than the v0.19.0 release.
- Gateway: ships with recent Docker Desktop.

## Configuration
Docs search: server name `docker-docs` in [docker-mcp.example.json](../configs/docker-mcp.example.json). It has one tool, `search_docker_docs`, annotated read-only, with one argument, `message`.

Hub and Gateway: not in any example config. Reasons under Security.

## Authentication
Docs search: none. Hub: `HUB_PAT_TOKEN`. Gateway: per server, through Docker Desktop secrets or OAuth.

## Capabilities
- Docs search: search of docs.docker.com, returning excerpts and source URLs.
- Hub, as listed by the image on 2026-12-03: `search`, `listRepositoriesByNamespace`, `getRepositoryInfo`, `checkRepository`, `listRepositoryTags`, `getRepositoryTag`, `checkRepositoryTag`, `listNamespaces`, `getPersonalNamespace`, `listAllNamespacesMemberOf`, `dockerHardenedImages`, and the write tools `createRepository` and `updateRepositoryInfo`.
- Gateway: runs and aggregates other MCP servers in containers.

## Permissions
Docs search: none. Hub: a personal access token with public or read-only scope. That scope is the only thing that stops the write tools.

## Security
- Docs search sends each query to Docker. Keep hostnames, logs, image names of private projects and other private data out of queries.
- Hub is not configured here: it has write tools and no read-only switch, no tool carries a read-only annotation, the image lags the releases, and its camelCase tool names do not fit the agent tool lists that the validator checks. Registry questions are covered by `docker-registry-operations` from command output.
- The Gateway hides server names behind its own, so agents' `mcp__<server>__<tool>` names would not match, and the validator could not check them.
- Mounting the Docker socket into any MCP server gives root-equivalent host access. Do not do it; use [docker-mcp](docker-engine.md) behind its read-only proxy.
- Never expose the Hub HTTP transport; it acts with the operator's token.

## Related agents
`docker-sre` uses the docs search.

## Related skills
`docker-docs`, `docker-registry-operations`, `docker-development`, `docker-supply-chain-security`
