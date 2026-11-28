# Kubernetes

**Status:** Custom, implemented. The Kubernetes project publishes no MCP server that we could find.

## Repository
[mcp/custom/kubernetes-mcp](../custom/kubernetes-mcp/README.md) in this repo.

Alternatives reviewed:

| Server | Publisher | Why it is not the default here |
|---|---|---|
| [containers/kubernetes-mcp-server](https://github.com/containers/kubernetes-mcp-server) | `containers` org, community | Generic resource read and, unless `read_only = true`, write, exec and Helm. Upstream calls that setting best effort |
| [Azure/aks-mcp](https://github.com/Azure/aks-mcp) | Microsoft | AKS only |
| [GoogleCloudPlatform/gke-mcp](https://github.com/GoogleCloudPlatform/gke-mcp) | Google | GKE only |

Choose `containers/kubernetes-mcp-server` if you need custom resources, Helm or several clusters.

## Installation
`uv sync --locked` in the server folder, or its Dockerfile.

## Configuration
Server name `kubernetes-mcp` in [claude-code.example.json](../configs/claude-code.example.json).

## Authentication
Kubeconfig, or the pod's service account in a cluster.

## Capabilities
Ten read-only tools: namespaces, pods, logs, events, deployments, rollouts, nodes, usage, endpoints.

## Permissions
[deploy/rbac.yaml](../custom/kubernetes-mcp/deploy/rbac.yaml): get and list only. No Secrets,
ConfigMaps, exec, port-forward or proxy.

## Security
GET-only allowlist, validated input, field selection, best-effort redaction, stdio only. See
[the security model](../custom/kubernetes-mcp/README.md#security-model).

## Related agents
`kubernetes-troubleshooter`, `incident-responder`, `log-triage-agent`

## Related skills
`kubernetes-troubleshooting`, `aws-eks-ecs-ops`, `incident-response`, `llm-data-masking`
