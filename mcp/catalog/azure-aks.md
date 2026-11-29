# Azure Kubernetes Service

**Status:** Official. Published by Microsoft (Azure).

## Repository
https://github.com/Azure/aks-mcp (latest release seen: v0.0.22). Documentation: the repository README
and https://learn.microsoft.com/azure/aks/

## Installation
Download the release binary and check its SHA-256; see [docs/azure.md](../../docs/azure.md#aks-mcp).
Azure CLI is required. `npx` is not available.

## Configuration
Server name `aks-mcp` in [azure-aks-mcp.example.json](../configs/azure-aks-mcp.example.json):
`--access-level readonly` and only the monitor, network, detectors and advisor components.
`AKS_MCP_COLLECT_TELEMETRY=false` turns off telemetry.

## Authentication
The existing `az login` session, a service principal, workload identity or managed identity. It runs
`az login` and `az account set` itself when the matching variables are set.

## Capabilities
Listed with that configuration: `aks_monitoring`, `aks_detector`, `aks_network_resources`,
`aks_advisor_recommendation`, and `call_kubectl`.

## Permissions
Reader on the cluster and node resource groups, Monitoring Reader, Log Analytics Reader.

## Security
- Microsoft states that `--access-level` is a guardrail and not a security boundary, and that calling
  the server equals a shell signed in as its identity.
- **`call_kubectl` stays exposed even when the kubectl component is not enabled** (v0.0.22). It can
  read Secrets. No agent here lists it; `kubernetes-mcp` covers the cluster. Remove the server's access
  to a kubeconfig if you do not need it.
- The compute component can run commands on nodes. It stays off.
- Local stdio only. Microsoft does not support remote hosting.

## Related agents
`azure-kubernetes-troubleshooter`

## Related skills
`aks-troubleshooting`, `aks-known-issues`, `azure-kubernetes`, `kubernetes-troubleshooting`

## Example uses
- "Run the node health detectors for this cluster over the last six hours."
- "Which NSG and route table apply to the node subnet?"
