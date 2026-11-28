# Terraform

**Status:** Official. Published by HashiCorp.

## Repository
https://github.com/hashicorp/terraform-mcp-server (latest release seen: v1.4.1)

## Installation
Docker image `hashicorp/terraform-mcp-server:1.4.1`. HashiCorp also hosts `https://mcp.terraform.io/mcp`.

## Configuration
Server name `terraform` in [claude-code.example.json](../configs/claude-code.example.json). Without
arguments only the `registry` toolset is on. HCP Terraform tools need `TFE_TOKEN` and the `terraform`
toolset; the example sets neither.

## Authentication
None for the public registry. `TFE_TOKEN` and `TFE_ADDRESS` for HCP Terraform or Enterprise.

## Capabilities
Provider, module and policy search and details, and latest versions from the public registry.

## Permissions
None in the default setup. For HCP Terraform, use a team token with read access to chosen workspaces.

## Security
- Leave `ENABLE_TF_OPERATIONS` unset. It turns on tools that require explicit approval.
- HashiCorp warns that the server may expose Terraform data to the client and model.
- It does not read local state or plans. Never paste state into a prompt; it can hold secrets.

## Related agents
`terraform-engineer`

## Related skills
`terraform-review`, `terraform-authoring`, `terragrunt-patterns`
