# Azure Resource Manager

**Status:** Official, public preview. Published by Microsoft.

## Repository
https://github.com/Azure/Azure-Resource-Manager-MCP. Documentation:
https://learn.microsoft.com/azure/azure-resource-manager/management/azure-resource-manager-mcp-overview

## Installation
Remote server at `https://mcp.management.azure.com`. Azure MCP Server 3.0.0 also proxies its
tools with an `arm_` prefix, and that is the route used here.

## Configuration
Server name `azure-arm` in [azure-arm-mcp.example.json](../configs/azure-arm-mcp.example.json), with only
read tools. It is separate from `azure` because of the sign-in behavior below. Opt in deliberately.
A direct connection from Claude needs a Microsoft Entra app registration with delegated `MCP.Access`:
https://learn.microsoft.com/azure/azure-resource-manager/management/azure-resource-manager-mcp-other-clients

## Authentication
Microsoft Entra ID, on behalf of the signed-in user. The proxy tries the pinned credential first, then
falls back to an interactive sign-in, which on Windows can use the default Windows account silently.

## Capabilities
Allowed here: run and validate Resource Graph queries, get resources and schemas, deployment status,
what-if, cost queries and retail prices. The remote server can also create deployments and resources
and run resource actions; those are not allowed here.

## Permissions
Reader, plus Cost Management Reader for cost. What-if needs a custom role.

## Security
- **The identity can differ from the one you pinned.** Run `az login` first, and confirm the tenant and
  subscription in the first answer. With `AZURE_TOKEN_CREDENTIALS=prod` there is no fallback, and the
  tools were not listed without a credential.
- `arm_get_resource` returns resource properties, which can include plain-text settings such as
  Container Apps environment values.
- A prompt is not an authorization boundary; RBAC is. Microsoft's governance guide also shows an Azure
  Policy that denies deployments from this server.
- A what-if preview does not cover every direct resource operation.
- Preview: tools and schemas can change.

## Related agents
`azure-sre`, `azure-infrastructure-engineer`, `azure-cost-optimizer`, `azure-security-auditor`

## Related skills
`azure-resource-lookup`, `azure-enterprise-infra-planner`, `cost-analysis`

## Example uses
- "List public IP addresses not attached to anything."
- "Preview this template against the test resource group."
