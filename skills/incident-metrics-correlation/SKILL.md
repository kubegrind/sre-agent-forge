---
name: incident-metrics-correlation
description: Correlate metrics with deployments, restarts, alerts, Kubernetes events and logs on one timeline to find what changed before an incident. Use when performance degraded after a release, several signals moved at once, or the user asks what changed and whether a deployment caused it.
---

# Incident Metrics Correlation

Put every signal on one timeline, and test whether a change explains the degradation.

## When to Use
- Degradation near a deployment, restart or configuration change
- Several metrics moved together and the order matters
- "What changed?" during or after an incident

## When Not to Use
- Running the incident and the postmortem, use incident-response instead
- Progressive delivery design, use argo-rollout-strategy instead
- One known symptom, use latency-investigation, host-metrics or kubernetes-metrics first

## Steps

1. **Onset.** Range-query the user-facing symptom and record the first abnormal sample in UTC. Its error is at least one scrape interval plus the `rate` window.
2. **Collect changes** from before the onset: annotations, rollouts, restarts, versions, alerts, events, traffic.
3. **Order them.** A cause comes before its effect. Anything after the onset is an effect or unrelated.
4. **Test the candidate**:
   - **Scope**: only the changed version, instance or zone degrades
   - **Dose**: more of the change, more of the effect
   - **Control**: an unchanged peer stays normal
   - **Reversal**: recovery after a rollback, if one already happened
5. **Look for a common cause** that moves both the change and the symptom, such as traffic.
6. **State the confidence**: high with order, scope and control; medium if one is missing; low for timing only.
7. **Recommend** a rollback or a fix for a human to decide.

## Queries

Metric and label names differ between systems. Discover them first, then adapt the queries. Replace sample values such as `shop` and `api`.

```promql
# restarted-recently
time() - process_start_time_seconds < 3600

# restarts-in-window
changes(process_start_time_seconds[1h]) > 0

# versions-running
count by (service, version) (app_build_info)

# version-appeared
count by (service, version) (app_build_info) unless count by (service, version) (app_build_info offset 1h)

# error-ratio-by-version
sum by (service, version) (rate(http_requests_total{code=~"5.."}[5m])) / (sum by (service, version) (rate(http_requests_total[5m])) > 0)

# p95-by-version
histogram_quantile(0.95, sum by (le, service, version) (rate(http_request_duration_seconds_bucket[5m])))

# traffic-change
sum by (service) (rate(http_requests_total[5m])) / (sum by (service) (rate(http_requests_total[5m] offset 1h)) > 0)

# alerts-firing
count by (alertname) (ALERTS{alertstate="firing"})
```

## MCP Tools

| Evidence | Tool |
|---|---|
| Symptom and changes in metrics | `prometheus`: `range_query`, `list_alerts`. `grafana`: `query_prometheus` |
| Deployment annotations | `grafana`: `get_annotations` |
| Rollouts and events | `kubernetes-mcp`: `get_rollout_status`, `get_pod_events`. `argocd`: `get_application` |
| Code changes | `github`: `list_commits`, `list_pull_requests` |
| Logs | `grafana`: `query_loki_logs` |

Use what is configured, and name the sources that were not available.

## Output Format
1. **Timeline** in UTC: time, signal, change, source
2. **Onset** and its uncertainty
3. **Candidates**: order, scope, dose, control, result
4. **Most likely cause** and confidence
5. **Not excluded**
6. **Recommendation** and verification

## Reference Material
- [Grafana annotations](https://grafana.com/docs/grafana/latest/dashboards/build-dashboards/annotate-visualizations/)

## Notes
- Correlation in time is not a cause. Without scope or control, say so.
- Clocks differ. Compare sources only within their error.
- A missing annotation does not mean that nothing was deployed.
