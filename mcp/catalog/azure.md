# Azure

**Status:** Official. Published by Microsoft.

## Repository
https://github.com/microsoft/mcp/tree/main/servers/Azure.Mcp.Server (npm `@azure/mcp`). Stable release
3.0.0; 4.0.0 was in beta when checked. Documentation: https://learn.microsoft.com/azure/developer/azure-mcp-server/

## Installation
Node.js 22 or later. The example runs `npx -y @azure/mcp@3.0.0`. Microsoft also ships container, .NET and PyPI packages.

## Configuration
Server name `azure` in [azure-mcp.example.json](../configs/azure-mcp.example.json). It uses
`--read-only`, `--disable-proxy-tools` and one `--tool` per allowed tool. Telemetry to Microsoft is on by default;
`AZURE_MCP_COLLECT_TELEMETRY=false` turns it off.

## Authentication
Microsoft Entra ID through the Azure Identity chain. `AZURE_TOKEN_CREDENTIALS` pins one type:
`AzureCliCredential` after `az login`, or `ManagedIdentityCredential` on an Azure host.

## Capabilities
The allowlist covers inventory, Resource Health, AppLens, Azure Monitor metrics and
logs, activity log, AKS metadata, role and policy assignments, Advisor, quota, compute, and Terraform
and Bicep schemas. Microsoft's public Learn server (`microsoft-learn`,
https://github.com/MicrosoftDocs/mcp) is in the same file for documentation. Version 3.0.0 lists 238 fewer tools with
`--read-only` than without it.

## Permissions
Reader, Monitoring Reader and Log Analytics Reader, at the narrowest scope. See
[docs/azure.md](../../docs/azure.md#permissions).

## Security
- `--read-only` alone still exposes `keyvault_secret_get`, App Service settings and Cosmos DB items.
  The allowlist removes them.
- Azure RBAC is the control. Do not sign in with an Owner account.
- **Without `--disable-proxy-tools`, the server also connects to remote Microsoft servers and can fall
  back to an interactive or Windows account sign-in even when another credential is pinned** (3.0.0
  source; `AZURE_TOKEN_CREDENTIALS=prod` prevents it). The flag keeps one identity in use.
- Logs can hold personal data.
- Do not expose the HTTP transport.

## Related agents
`azure-sre`, `azure-kubernetes-troubleshooter`, `azure-infrastructure-engineer`, `azure-cost-optimizer`, `azure-security-auditor`, `incident-responder`

## Related skills
`azure-incident-response`, `azure-rbac-review`, `azure-diagnostics`, `azure-resource-lookup`, `cost-analysis`

## Example uses
- "Is anything in resource group X unhealthy, and what changed today?"
- "Who holds Owner on this subscription?"
