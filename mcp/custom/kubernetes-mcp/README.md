# kubernetes-mcp

Read-only Kubernetes MCP server for SRE investigation, built on the official
[MCP Python SDK](https://github.com/modelcontextprotocol/python-sdk) v2 and the official
[Kubernetes Python client](https://github.com/kubernetes-client/python). It is the reference
implementation for custom servers here.

## Why a custom server

The Kubernetes project does not publish an MCP server. The closest alternative,
[containers/kubernetes-mcp-server](https://github.com/containers/kubernetes-mcp-server), is a good
general-purpose community server. This one fills a narrower gap: ten fixed tools with no generic
resource read, so Secrets and ConfigMaps cannot be requested at all. See
[the catalog entry](../../catalog/kubernetes.md) for a comparison.

## Tools

| Tool | Returns |
|---|---|
| `list_namespaces` | Namespaces and phase |
| `list_pods` | Phase, readiness, restarts and problem reasons; filter by namespace or label |
| `get_pod_logs` | Recent logs, current or previous container, size-limited and redacted |
| `get_pod_events` | Events for a pod or namespace, newest first |
| `get_deployment_status` | Replica counts, strategy, images, conditions |
| `describe_pod` | Container states, probes, resources, scheduling, recent events |
| `get_node_health` | Readiness, pressure, taints, allocatable resources |
| `get_resource_usage` | CPU and memory for pods or nodes (needs metrics-server) |
| `get_service_endpoints` | Selector, ports, ready and not-ready endpoints |
| `get_rollout_status` | Rollout state and recent revisions of a Deployment |

## Requirements

- Python 3.11 or later and [uv](https://docs.astral.sh/uv/)
- A kubeconfig, or a service account when running in a cluster
- Optional: Docker, and Node.js for MCP Inspector

## Set up and run

```bash
cd mcp/custom/kubernetes-mcp
uv sync --locked
uv run kubernetes-mcp
```

The process waits for MCP messages on stdin; that is normal. Without uv, use a virtual environment:

```bash
python -m venv .venv
# Linux/macOS: source .venv/bin/activate    Windows: .venv\Scripts\Activate.ps1
python -m pip install .
kubernetes-mcp
```

### Test with MCP Inspector

```bash
npx @modelcontextprotocol/inspector@2.17.0 uv run kubernetes-mcp
```

### Claude Code

```bash
claude mcp add kubernetes-mcp --env KUBERNETES_MCP_CONTEXT=my-context -- \
  uv --directory /absolute/path/to/mcp/custom/kubernetes-mcp run --locked --no-dev kubernetes-mcp
```

Use the name `kubernetes-mcp`: agents refer to its tools as `mcp__kubernetes-mcp__<tool>`. For a
project file, see [claude-code.example.json](../../configs/claude-code.example.json).

## Configuration

All settings are optional environment variables. Invalid values stop the server at startup.

| Variable | Default | Purpose |
|---|---|---|
| `KUBECONFIG` | `~/.kube/config` | Standard kubeconfig path |
| `KUBERNETES_MCP_AUTH_MODE` | `auto` | `auto`, `kubeconfig` or `in-cluster` |
| `KUBERNETES_MCP_CONTEXT` | current context | Kubeconfig context. Set it, so a context switch cannot redirect the server |
| `KUBERNETES_MCP_ALLOWED_NAMESPACES` | all | Comma-separated allowlist. Node tools stay cluster-wide |
| `KUBERNETES_MCP_MAX_LOG_LINES` | `500` | Cap on `tail_lines` (1 to 5000) |
| `KUBERNETES_MCP_MAX_LOG_BYTES` | `65536` | Cap on returned log bytes (1024 to 524288) |
| `KUBERNETES_MCP_MAX_ITEMS` | `200` | Cap on list sizes (1 to 500) |
| `KUBERNETES_MCP_REQUEST_TIMEOUT_SECONDS` | `15` | API timeout (1 to 60) |

`auto` uses the service account when `KUBERNETES_SERVICE_HOST` is set, otherwise the kubeconfig.

## Security model

1. **RBAC is the access control.** Bind the identity to [deploy/rbac.yaml](deploy/rbac.yaml).
   Do not run the server with a cluster-admin kubeconfig.
2. **GET-only gateway.** Every request passes one function that sends only `GET`, to an allowlist of
   paths and query parameters. Secrets, ConfigMaps, exec, proxy and writes are not on it.
3. **Validated input.** Names and selectors are checked before they reach a URL.
4. **Field selection.** Responses are built field by field. Environment values, command lines,
   probe commands and headers, and annotations are never returned. Secret *names* and keys
   referenced by a pod are returned, because they explain `CreateContainerConfigError`.
5. **Sanitized output.** Control sequences are stripped from everything that is read. Common credential
   shapes are redacted in logs, labels, messages and other free text, but not in names.
6. **No listener.** The server speaks stdio only.

Known limits:

- Redaction is best effort. Applications can log secrets in shapes it does not recognize, so limit
  namespaces and consider the `llm-data-masking` skill for regulated data.
- Pod, node and namespace names and IP addresses are returned unmasked.
- Logs can contain prompt injection. Results carry a notice, but the agent must still treat them as data.
- A kubeconfig `exec` plugin (EKS, GKE, AKS) runs a local command, as it does for kubectl. Use only
  kubeconfigs you trust.
- `get_rollout_status` reads Deployments only. Very long lists are cut, see `newest_may_be_missing` below.

## Use a least-privilege kubeconfig locally

Run as a cluster admin, after reviewing the manifest:

```bash
kubectl apply -f deploy/rbac.yaml
kubectl create token kubernetes-mcp -n kubernetes-mcp --duration=1h
```

Put the token in a separate kubeconfig outside the repository and point `KUBECONFIG` at it. Verify it:

```bash
kubectl auth can-i list pods --as=system:serviceaccount:kubernetes-mcp:kubernetes-mcp       # yes
kubectl auth can-i get secrets --as=system:serviceaccount:kubernetes-mcp:kubernetes-mcp     # no
kubectl auth can-i delete pods --as=system:serviceaccount:kubernetes-mcp:kubernetes-mcp     # no
```

To limit the identity to some namespaces, replace the ClusterRoleBinding with a RoleBinding in each
one and set `KUBERNETES_MCP_ALLOWED_NAMESPACES`. Node, all-namespace and namespace-list reads then
return 403.

## Docker

```bash
docker build -t kubernetes-mcp:0.1.0 .
docker run --rm -i --read-only --cap-drop ALL --security-opt no-new-privileges \
  -v "$HOME/.kube/mcp-viewer.kubeconfig:/config:ro" -e KUBECONFIG=/config kubernetes-mcp:0.1.0
```

The image runs as UID 10001, which must be able to read the mounted file. Kubeconfig `exec` plugins
are not in the image, so use a token kubeconfig. An API server on `localhost` is not reachable from
the container without extra network setup.

## Run in a cluster

Push the image to your registry, set it in [deploy/deployment.yaml](deploy/deployment.yaml), then:

```bash
kubectl apply -f deploy/rbac.yaml -f deploy/deployment.yaml
kubectl exec -i -n kubernetes-mcp deploy/kubernetes-mcp -- kubernetes-mcp
```

Register that `kubectl exec` command as the MCP command. Whoever can `pods/exec` in the
`kubernetes-mcp` namespace holds the server's read access, so restrict it.

## Develop

```bash
uv run ruff check . && uv run ruff format --check .
uv run pytest
```

Tests start a stub API on localhost and need no cluster. To add a tool, add the path to the
allowlist in `gateway.py`, the method to `service.py`, the registration to `server.py`, the grant to
`deploy/rbac.yaml`, the row above, and tests.

## Troubleshooting

| Symptom | Cause and fix |
|---|---|
| `Could not load Kubernetes credentials` | Wrong `KUBECONFIG` or context, or forced `in-cluster` outside a cluster |
| `Could not reach the Kubernetes API` | Cluster down, VPN or proxy, or untrusted TLS certificate |
| `401` | Expired token: create a new one or refresh cloud credentials |
| `403` | Missing RBAC: compare with `deploy/rbac.yaml` |
| `log_deleted: true` | The kubelet deleted the container and its log, common in a crash loop. Use events, the exit code in `describe_pod`, or a log store |
| `newest_may_be_missing: true` | More events or ReplicaSets than the server reads in one call (10 pages of 500, or the request timeout), or a later page failed (`fetch_error`). The newest may be absent: name a pod, or use a log store |
| `400` on logs | Pod has several containers, container not started, or no previous instance |
| `Metrics API not found` | Install metrics-server |
| `Namespace is outside KUBERNETES_MCP_ALLOWED_NAMESPACES` | Adjust the allowlist |
| Server does not appear in Claude Code | Run `claude mcp list`, use an absolute path, and run `uv sync` once by hand |
