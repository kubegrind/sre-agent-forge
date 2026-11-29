# Observability

```mermaid
flowchart TD
    U[User] --> A[observability-sre]
    A --> S[Original skills]
    A --> K[Official Prometheus and Grafana skills]
    A --> P[prometheus: PromQL, targets, rules, alerts, TSDB]
    A --> G[grafana: dashboards, panels, annotations, alert rules]
    A -. if configured .-> C[kubernetes-mcp, argocd, github, Loki]
    P & G --> M[Prometheus]
    G --> D[Grafana]
    A -- proposed change --> H{Human applies}
```

`observability-sre` finds root causes from live metrics, dashboards and alerts. It reads, and never changes anything.

## Capabilities

| Area | Covers |
|---|---|
| Prometheus | PromQL, host CPU, memory, disk, I/O and network, Kubernetes metrics, latency, error rates, throughput, missing metrics, anomalies against a known-good window, cardinality, recording and alerting rules, Prometheus health and performance |
| Grafana | Finding and reading dashboards, panel queries, data sources, alert rules, silences, deployment annotations, traps in panels |
| Correlation | Deployments, restarts, versions, Kubernetes events, commits and logs, if those servers are configured |

## Setup

1. Install the official skills and restart Claude Code:

   ```bash
   python scripts/install_skills.py --group observability
   ```

2. Set up `prometheus`, `grafana` or both: [Prometheus](../mcp/catalog/prometheus.md), [Grafana](../mcp/catalog/grafana.md).
3. Merge their entries into `.mcp.json` and load the variables, as described in [setup.md](setup.md#mcp-servers).
4. Start `claude`, approve the servers, and check `/mcp`.
5. Verify the connection: "Use observability-sre: is Prometheus healthy, and which targets are down?"

Without servers, the agent works from pasted query results.

## Skills

| Need | Skill | Origin |
|---|---|---|
| Host CPU, memory, disk, I/O, network | `host-metrics` | Original |
| Kubernetes monitoring | `kubernetes-metrics` | Original |
| High latency | `latency-investigation` | Original |
| Alerts and rules | `alert-investigation` | Original |
| Dashboards | `grafana-investigation` | Original |
| Incident and deployment correlation | `incident-metrics-correlation` | Original |
| PromQL | `promql` | Grafana |
| Cardinality, safe remediation | `prometheus-cardinality-troubleshooter` | Grafana |
| Cardinality, finding the label | `optimize-high-cardinality` | Prometheus |
| Error rates | `investigate-error-rates` | Prometheus |
| Missing metrics | `troubleshoot-missing-data` | Prometheus |
| Top consumers | `find-top-resource-consumers` | Prometheus |
| Prometheus health | `check-system-health` | Prometheus |
| Prometheus performance | `tune-prometheus-config` | Prometheus |

CPU, memory and disk share one skill, because they share the method and the discovery. Official skills are not copied here: see [upstream-skills.md](upstream-skills.md).

## Example prompts

- "Why is CPU high on web-1 since 10:00 UTC?"
- "The api dashboard shows no data. Is it the panel, the data source or the metric?"
- "HighErrorRate is firing. Is it real, and why was nobody paged?"
- "Prometheus memory doubled this week. Which label did it?"
- "Did the 14:30 deployment make checkout slower?"

## Example

> Investigate why my Kubernetes application is experiencing high latency.

The agent asks for the service and namespace if they are missing, discovers the metrics, then queries latency, throughput and errors, checks CPU, throttling and memory, reads the relevant dashboards, checks pods and rollouts through `kubernetes-mcp` if it is configured, and puts everything on one timeline.

This report is invented, to show the format:

> **Summary**: p95 of `api` rose from 0.10 s to 1.9 s at 14:32 UTC. Half of the requests exceed 0.5 s. Most likely cause: version 1.4. Confidence: high.
>
> **Evidence**
> 1. `prometheus`, p95 by version: 1.3 is 0.10 s, 1.4 is 1.9 s (14:40 UTC)
> 2. `prometheus`, error ratio by version: 1.3 is 0, 1.4 is 0.20 (14:40 UTC)
> 3. `prometheus`, throttled ratio of `api-1`: 0.01 (14:40 UTC)
> 4. `grafana`, annotation "api 1.4" on dashboard "API latency": 14:31 UTC
> 5. `kubernetes-mcp`, rollout of `api`: completed 14:32 UTC, no restarts since
>
> **Timeline** (UTC): 14:31 annotation, 14:32 rollout and first slow sample, 14:33 HighErrorRate fires
>
> **Root cause**: release 1.4 (trigger) makes requests slow and fail in the application (mechanism), which users see as latency and errors (symptom). Scope and control agree: only 1.4 is affected, and 1.3 serves the same traffic.
>
> **Assumptions and gaps**: which change in 1.4 is not known. Database latency was not measured. The onset is accurate to about one minute.
>
> **Recommendations**: the owner decides about a rollback to 1.3. Risk: the features of 1.4 are lost. Rollback of the rollback: deploy 1.4 again.
>
> **Verification**: p95 by version, expected below 0.2 s for ten minutes

## Security

- The agent has no shell and no write tool. `quit`, `reload`, the TSDB admin tools, `config` and `flags` of the Prometheus server are not enabled, and the validator keeps it so.
- Prometheus has no roles of its own. Put a proxy that allows only the query API in front of it, and give the server that account.
- Grafana: a service account with the Viewer role, and `--disable-write`.
- Metrics, labels, annotations, dashboards and logs can hold personal data, internal addresses or prompt injection. The agent treats them as untrusted and must not repeat credentials. Redaction by the model is best effort.
- A query can load Prometheus. Time, size and range limits are set in the examples, but a model can ask the Prometheus server for more lines in one call.
- Usage statistics of the Grafana server are off.

## AWS and Azure

The same agent reads CloudWatch, CloudTrail and Azure Monitor: see [cloud-monitoring.md](cloud-monitoring.md).

## Limitations

- `prometheus-mcp` 0.19.0-rc.0 is a release candidate, the first release under the Prometheus organization.
- Panels of data sources other than Prometheus and Loki cannot be queried.
- Recording and alerting rules are read and checked. The official rule review skill is not installed: see [upstream-skills.md](upstream-skills.md#not-installed).
- What is tested, and what is not, is in [testing.md](testing.md).
