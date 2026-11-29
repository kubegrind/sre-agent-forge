---
name: host-metrics
description: Investigate host CPU, memory, disk, I/O and network with Prometheus and node_exporter metrics, including saturation, pressure, trends and anomalies. Use when the user asks why CPU is high, memory is under pressure, a disk fills or is slow, or network errors rise, and metrics are available. For evidence from the host itself use linux-troubleshooting.
---

# Host Metrics

Find which host resource is saturated, since when, and whether it explains the symptom.

## When to Use
- High CPU, load, steal or throttling on hosts
- Memory pressure, swapping or OOM kills
- Disks that fill, run out of inodes or are slow
- Network throughput, errors, drops or retransmits
- Capacity trends

## When Not to Use
- Pods, requests and limits, use kubernetes-metrics instead
- Logs, services and processes on the host, use linux-troubleshooting instead
- Ranking the top consumers, use Prometheus's find-top-resource-consumers (see docs/upstream-skills.md)
- Writing or optimizing a query, use Grafana's promql (see docs/upstream-skills.md)

## Steps

1. **Confirm the data.** `up` for the exporter, the scrape interval, and which of the metrics below exist.
2. **Compare with normal.** Query the same expression over a known-good window, such as the same hour a day before. A high value is an anomaly only if it differs from normal.
3. **Use, saturation, errors**, for each resource. Utilization alone proves nothing: look for waiting (pressure, queue, latency) and errors.
4. **Find the start.** Range-query the saturated signal, and note the first abnormal time in UTC.
5. **Check that it explains the symptom.** The resource must be saturated before the symptom starts, on the hosts that show it.
6. **Report** facts with query, value and time. Give the confidence and what would exclude other causes.

## Queries

Metric and label names differ between systems. Discover them first, then adapt the queries. Replace sample values such as `shop` and `api`.

```promql
# cpu-busy
1 - avg by (instance) (rate(node_cpu_seconds_total{mode="idle"}[5m]))

# cpu-by-mode
avg by (instance, mode) (rate(node_cpu_seconds_total{mode!="idle"}[5m]))

# load-per-core
sum by (instance) (node_load5) / count by (instance) (node_cpu_seconds_total{mode="idle"})

# cpu-pressure
rate(node_pressure_cpu_waiting_seconds_total[5m])

# memory-available-ratio
node_memory_MemAvailable_bytes / node_memory_MemTotal_bytes

# memory-pressure
rate(node_pressure_memory_waiting_seconds_total[5m])

# major-page-faults
rate(node_vmstat_pgmajfault[5m])

# oom-kills
increase(node_vmstat_oom_kill[1h]) > 0

# disk-used-ratio
1 - node_filesystem_avail_bytes{fstype!~"tmpfs|squashfs|overlay"} / node_filesystem_size_bytes{fstype!~"tmpfs|squashfs|overlay"}

# inodes-used-ratio
1 - node_filesystem_files_free{fstype!~"tmpfs|squashfs|overlay"} / (node_filesystem_files{fstype!~"tmpfs|squashfs|overlay"} > 0)

# disk-full-in-4h
predict_linear(node_filesystem_avail_bytes{fstype!~"tmpfs|squashfs|overlay"}[1h], 4 * 3600) < 0

# disk-io-busy
rate(node_disk_io_time_seconds_total[5m])

# disk-read-latency
rate(node_disk_read_time_seconds_total[5m]) / (rate(node_disk_reads_completed_total[5m]) > 0)

# network-throughput
rate(node_network_receive_bytes_total{device!="lo"}[5m])

# network-errors
rate(node_network_receive_errs_total{device!="lo"}[5m]) + rate(node_network_transmit_errs_total{device!="lo"}[5m])

# network-drops
rate(node_network_receive_drop_total{device!="lo"}[5m])

# tcp-retransmit-ratio
rate(node_netstat_Tcp_RetransSegs[5m]) / (rate(node_netstat_Tcp_OutSegs[5m]) > 0)
```

## Reading the results

| Observation | Supports | Does not prove |
|---|---|---|
| `cpu-busy` near 1 and `cpu-pressure` above about 0.3 | CPU saturation | Which process |
| `cpu-busy` near 1 and little pressure | A busy host that keeps up | A problem |
| `cpu-by-mode` high in `steal` | The hypervisor takes CPU | A fault inside the host |
| `cpu-by-mode` high in `iowait`, `disk-io-busy` near 1 | Slow storage, not CPU | Which workload |
| Low `memory-available-ratio` with `memory-pressure` or `major-page-faults` | Memory pressure | A leak, unless it grows steadily |
| Low free memory, high available | Normal page cache | A problem |
| `oom-kills` | The kernel killed something | Host-wide shortage: it can be one cgroup limit |
| `disk-full-in-4h` | A trend | Certainty: it is linear |

## MCP Tools

| Step | `prometheus` | `grafana` |
|---|---|---|
| Discover | `label_values` on `__name__`, `metric_metadata` | `list_prometheus_metric_names` |
| Query | `query`, `range_query` | `query_prometheus` |

## Output Format
1. **Resource and hosts**, start time
2. **Facts**: query, value, normal value, time
3. **Cause** and confidence
4. **Not excluded**
5. **Recommendation** for a human, and the query that verifies it

## Reference Material
- [node_exporter](https://github.com/prometheus/node_exporter)
- [Pressure stall information](https://docs.kernel.org/accounting/psi.html)

## Notes
- A `rate()` window needs at least four scrape intervals.
- An empty result is not zero. It can mean a missing metric, a wrong label or a stale target.
- Averages hide one bad core or host. Check the maximum as well.
