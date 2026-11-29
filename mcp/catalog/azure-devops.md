# Azure DevOps

**Status:** Official. Published by Microsoft.

## Repository
https://github.com/microsoft/azure-devops-mcp (npm `@azure-devops/mcp`, 2.11.0). Documentation:
https://learn.microsoft.com/azure/devops/mcp-server/remote-mcp-server

## Installation
Node.js. Microsoft recommends the remote server (`https://mcp.dev.azure.com/{organization}`) and plans
for it to replace the local one, but Claude Code needs a custom Microsoft Entra app for it. The example
uses the local server.

## Configuration
Server name `azure-devops` in [azure-devops-mcp.example.json](../configs/azure-devops-mcp.example.json),
limited to the core, pipelines and repositories domains. For the remote server, send
`X-MCP-Readonly: true`.

## Authentication
`--authentication azcli` uses the `az login` session.

## Capabilities
Projects, builds, logs, pipeline runs, repositories, pull requests. Agents here list only
`pipelines_build`, `pipelines_run` and `repo_pull_request`, which the server marks read-only.

## Permissions
Azure DevOps Readers on the chosen projects.

## Security
- **The local server has no read-only switch.** It also registers write tools such as
  `pipelines_write` and `repo_file_write`. Permissions and the agents' tool lists are the limit.
- Pipeline logs can contain secrets and untrusted text.

## Related agents
`incident-responder`, `azure-infrastructure-engineer`

## Related skills
`azure-incident-response`, `incident-response`

## Example uses
- "Which pipeline runs finished in the hour before the alert?"
