# Microsoft Foundry

**Status:** Official, public preview. Published by Microsoft.

## Repository
Remote server, documented at https://learn.microsoft.com/azure/foundry/mcp/get-started. Listed in
https://github.com/microsoft/mcp. Skill: `microsoft-foundry` in https://github.com/microsoft/azure-skills

## Installation
Remote server at `https://mcp.ai.azure.com`.

## Configuration
Not in an example config. It offers read and write operations, and we found no documented read-only
switch. Sign-in from Claude Code was not tested.

## Authentication
Microsoft Entra ID user sign-in.

## Capabilities
Models, deployments, agents, evaluations and knowledge in Foundry projects.

## Permissions
Microsoft's guide asks for Contributor or higher on the project, which conflicts with read-only use here.

## Security
- Microsoft does not recommend the preview for production workloads.
- Model deployments cost money. Keep write tools behind approval.

## Related agents
None yet.

## Related skills
`mlops-engineering`, `llm-cost-optimizer`

## Example uses
- "Which model deployments exist in this project?"
