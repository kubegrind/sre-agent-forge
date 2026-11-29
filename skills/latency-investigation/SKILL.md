---
name: latency-investigation
description: Investigate high request latency with metrics, from the user-facing percentile to the saturated resource, slow dependency, traffic change or release behind it. Use when an API or application is slow, p95 or p99 rises, a latency SLO burns, or the user asks why a Kubernetes application has high latency.
---

# Latency Investigation

Find what makes requests slow, and prove it with a timeline.

## When to Use
- p95 or p99 latency rises, or a latency alert fires
- A service or an application on Kubernetes is slow
- A latency SLO burns

## When Not to Use
- Failing requests, use Prometheus's investigate-error-rates first (see docs/upstream-skills.md)
- Defining the latency objective, use slo-architect instead
- Writing the query, use Grafana's promql (see docs/upstream-skills.md)

## Steps

1. **Quantify.** Percentiles and the share of slow requests, now and in a known-good window. Note the first abnormal time.
2. **Narrow.** Split by service, route, instance and version. One of them usually stands out.
3. **Traffic and errors.** More requests, a different mix, retries or errors at the same time.
4. **Saturation.** CPU and throttling, memory, queues and pools: host-metrics and kubernetes-metrics.
5. **Dependencies.** Latency of databases and downstream services as seen by the caller.
6. **Change.** Deployments, restarts and configuration at the start time: incident-metrics-correlation.
7. **Decide.** The cause starts before the latency, is on its path, and differs from the good window. State the confidence.
8. **Recommend** for a human to apply.

## Queries

Metric and label names differ between systems. Discover them first, then adapt the queries. Replace sample values such as `shop` and `api`.

```promql
# p95
histogram_quantile(0.95, sum by (le, service) (rate(http_request_duration_seconds_bucket[5m])))

# p95-by-route
histogram_quantile(0.95, sum by (le, service, route) (rate(http_request_duration_seconds_bucket[5m])))

# p95-against-yesterday
histogram_quantile(0.95, sum by (le, service) (rate(http_request_duration_seconds_bucket[5m]))) / histogram_quantile(0.95, sum by (le, service) (rate(http_request_duration_seconds_bucket[5m] offset 1d)))

# mean
sum by (service) (rate(http_request_duration_seconds_sum[5m])) / (sum by (service) (rate(http_request_duration_seconds_count[5m])) > 0)

# slow-share
1 - sum by (service) (rate(http_request_duration_seconds_bucket{le="0.5"}[5m])) / (sum by (service) (rate(http_request_duration_seconds_count[5m])) > 0)

# throughput
sum by (service) (rate(http_request_duration_seconds_count[5m]))

# error-ratio
sum by (service) (rate(http_requests_total{code=~"5.."}[5m])) / (sum by (service) (rate(http_requests_total[5m])) > 0)

# in-flight
sum by (service) (http_requests_in_flight)
```

## Reading the results

| Observation | Supports |
|---|---|
| p95 up, mean flat | A few slow requests: one route, instance, or dependency |
| p95 and mean up, throughput up | Load or saturation |
| p95 up, throughput down, in-flight up | Queueing behind something slow |
| p95 up on one version | That release |
| p95 equal to the highest bucket bound | The real value is higher: the histogram cannot show it |

## MCP Tools

| Step | Tool |
|---|---|
| Quantify, narrow | `prometheus`: `query`, `range_query`, `exemplar_query`. `grafana`: `query_prometheus` |
| Dashboards | `grafana`: `search_dashboards`, `get_dashboard_panel_queries` |
| Workload | `kubernetes-mcp`: `list_pods`, `get_pod_events`, `get_rollout_status` |

## Output Format
1. **Impact**: service, percentile now and normal, share of slow requests, start
2. **Facts**: query, value, time
3. **Root cause** and confidence, as trigger, mechanism, symptom
4. **Not excluded**
5. **Recommendation**: change, risk, rollback
6. **Verification**: the query and the value that proves recovery

## Reference Material
- [Histograms and summaries](https://prometheus.io/docs/practices/histograms/)

## Notes
- Never average percentiles. Aggregate buckets by `le`, then compute the quantile.
- `histogram_quantile` interpolates inside a bucket. With wide buckets it is an estimate.
- With few requests, a percentile is noise. Give the request count.
- Latency and errors can hide each other: fast failures lower latency.
