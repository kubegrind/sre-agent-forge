---
name: kubernetes-metrics
description: Investigate Kubernetes nodes, pods and workloads with Prometheus metrics from cAdvisor and kube-state-metrics, including CPU throttling, memory against limits, OOM kills, restarts, pending pods, unavailable replicas and node conditions. Use when a workload is resource-starved or restarting and metrics are available, or when the user asks about pod or cluster resource usage.
---

# Kubernetes Metrics

Find resource exhaustion and unhealthy workloads from metrics.

## When to Use
- Pods that are throttled, OOM killed, restarting or near their limits
- Nodes that are not ready or overcommitted
- Deployments with unavailable replicas
- Usage over time, which `kubectl top` cannot show

## When Not to Use
- Events, logs, scheduling reasons and manifests, use kubernetes-troubleshooting instead
- Hosts outside the view of the cluster, use host-metrics instead
- GPUs, use gpu-kubernetes-troubleshooting instead

## Steps

1. **Detect the sources.** `container_*` comes from cAdvisor, `kube_*` from kube-state-metrics. If one is missing, say which questions it leaves open.
2. **Scope**: namespace, workload, nodes, time.
3. **Workload health**: replicas, pending pods, restarts, termination reason.
4. **Resources**: usage against requests and limits, throttling.
5. **Nodes**: conditions and overcommit, if several workloads suffer.
6. **Correlate** with events and rollouts through `kubernetes-mcp` if it is available.
7. **Report** with query, value and time.

## Queries

Metric and label names differ between systems. Discover them first, then adapt the queries. Replace sample values such as `shop` and `api`.

```promql
# pod-cpu
sum by (namespace, pod) (rate(container_cpu_usage_seconds_total{namespace="shop", container!=""}[5m]))

# cpu-throttled-ratio
sum by (namespace, pod, container) (rate(container_cpu_cfs_throttled_periods_total{container!=""}[5m])) / (sum by (namespace, pod, container) (rate(container_cpu_cfs_periods_total{container!=""}[5m])) > 0)

# memory-of-limit
sum by (namespace, pod, container) (container_memory_working_set_bytes{container!=""}) / sum by (namespace, pod, container) (kube_pod_container_resource_limits{resource="memory"} > 0)

# oom-killed
kube_pod_container_status_last_terminated_reason{reason="OOMKilled"} == 1

# restarts
increase(kube_pod_container_status_restarts_total[1h]) > 0

# pods-not-running
sum by (namespace, pod, phase) (kube_pod_status_phase{phase=~"Pending|Unknown|Failed"}) > 0

# waiting-reason
sum by (namespace, pod, reason) (kube_pod_container_status_waiting_reason) > 0

# deployment-unavailable
kube_deployment_status_replicas_unavailable > 0

# node-not-ready
kube_node_status_condition{condition="Ready", status="true"} == 0

# node-pressure
kube_node_status_condition{condition=~"MemoryPressure|DiskPressure|PIDPressure", status="true"} == 1

# node-cpu-requested-ratio
sum by (node) (kube_pod_container_resource_requests{resource="cpu"}) / sum by (node) (kube_node_status_allocatable{resource="cpu"})
```

## Reading the results

| Observation | Supports | Does not prove |
|---|---|---|
| `cpu-throttled-ratio` above about 0.25 with rising latency | The CPU limit slows the container | That the node lacks CPU |
| `memory-of-limit` near 1, then `oom-killed` | The memory limit is hit | A leak: check if usage grows after each restart |
| `restarts` without `oom-killed` | Crash or failed probe | Resources as the cause |
| `node-cpu-requested-ratio` near 1 with pending pods | Scheduling capacity | High real usage |

## MCP Tools

| Step | Tool |
|---|---|
| Metrics | `prometheus`: `query`, `range_query`. `grafana`: `query_prometheus` |
| Workload state | `kubernetes-mcp`: `list_pods`, `describe_pod`, `get_pod_events`, `get_rollout_status` |

## Output Format
1. **Workload and scope**
2. **Facts**: query, value, limit, time
3. **Cause** and confidence
4. **Not excluded**, and sources that are missing
5. **Recommendation** for a human, and the query that verifies it

## Reference Material
- [kube-state-metrics](https://github.com/kubernetes/kube-state-metrics/tree/main/docs)
- [Metrics for Kubernetes system components](https://kubernetes.io/docs/concepts/cluster-administration/system-metrics/)

## Notes
- Use the working set for memory. The kubelet evicts by it, and usage includes page cache.
- `last_terminated_reason` stays until the next termination. Check `restarts` for the time.
- A container without a limit is missing from `memory-of-limit`.
