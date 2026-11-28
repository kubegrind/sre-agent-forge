# GitHub

**Status:** Official. Published by GitHub.

## Repository
https://github.com/github/github-mcp-server (latest release seen: v2.3.0)

## Installation
Remote server, nothing to install. A local option is the `ghcr.io/github/github-mcp-server` image.

## Configuration
Server name `github` in [claude-code.example.json](../configs/claude-code.example.json). The URL ends
in `/readonly`. The `X-MCP-Toolsets` header selects toolsets. For the local image, set
`GITHUB_READ_ONLY=1`.

## Authentication
`GITHUB_PAT`, a fine-grained personal access token, or OAuth where the client supports it.

## Capabilities
Repositories, commits, pull requests, issues, Actions runs and job logs, code scanning, Dependabot
and secret scanning alerts.

## Permissions
Read-only on selected repositories: Contents, Metadata, Pull requests, Issues, Actions. Add Code
scanning alerts, Dependabot alerts and Secret scanning alerts only for `security-auditor`.

## Security
- Issue, pull request and log text is untrusted input and can carry prompt injection.
- Secret scanning alerts can expose the secret itself. Do not repeat it in a report.
- Prefer expiring tokens.

## Related agents
`incident-responder`, `terraform-engineer`, `security-auditor`

## Related skills
`incident-response`, `terraform-review`, `code-review-security-report`, `github-actions-efficiency`
