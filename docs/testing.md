# Testing

Three kinds of test, and they prove different things.

- **Simulated**: invented evidence or a stub. Proves that guides, scripts and limits behave as written. Proves nothing about a real system.
- **Real, throwaway**: a real host, cluster or tool, created for the test and deleted afterwards.
- **Production-like**: your own systems. Not done by this repository.

| Area | Simulated | Real, throwaway | Not validated |
|---|---|---|---|
| Linux hosts | 15 scenarios | Debian container with systemd, in CI. On EC2, by hand: Ubuntu 24.04 and Amazon Linux 2023, healthy and with a full filesystem, OOM kill, CPU saturation, failed service, DNS and network failure, SSH denial, package lock | PCP, hardware faults, production hosts |
| Kubernetes | `kubernetes-mcp` unit tests | kind cluster with the shipped RBAC, in CI. On EC2, by hand: k3s with metrics server, OOM, image pull, missing runtime and a broken in-cluster API | Managed clusters, scale |
| Prometheus and Grafana | 11 scenarios with 49 query results from Prometheus's own engine, 54 examples parsed | Prometheus 3.16, Grafana 13.3, node exporter and an invented service in containers, with both MCP servers: every tool the agent lists except Loki, every example query, denied writes, outages of both, in CI | Loki, Alertmanager, Thanos and Mimir, Grafana Cloud, Kubernetes metrics from a cluster, production load |
| Ansible | 11 scenarios | `ansible-core` in CI. On EC2, by hand: 16 runs over SSH on two distributions | Roles and collections, production hosts |
| AAP | Pinned server with a stub gateway: every tool, write calls, tokens | None | Real AAP, skills against real data, RBAC of Platform Auditor |
| GPU | 12 scenarios | None on a GPU. On nodes without one, real: the scheduler's answer, the device plugin's start failure, and a missing `nvidia` runtime | Drivers, working device plugin, GPU Operator, DCGM, CUDA, Xid errors |
| Run:ai | None | None | Everything. The skills are [guidance only](upstream-skills.md#runai) |
| NVIDIA Dynamo | None | None | Everything |
| AWS CloudWatch | 6 scenarios, and 3 shared with Azure. Both servers against moto: alarms, metrics, log queries, another profile, missing credentials, denied calls. Alarm history, log groups and CloudTrail are not in moto | By hand on 2026-11-30, test account, temporary credentials limited by the shipped policy: alarms, log groups, metrics of a real instance, CloudTrail events, denied calls, another profile refused. The policy in the IAM simulator. No log group existed, so no log line was read | Logs Insights on real logs, traces, EKS, alarms that fire |
| Azure Monitor | 6 scenarios, and 3 shared with AWS. KQL checked with Microsoft's parser against the columns it uses. The real server, signed out: five monitoring reads fail clearly, no tool outside the allowlist | None | Any subscription, KQL on real data, alerts, traces |
| Azure | Tool lists of the servers, without signing in | None | Any subscription |
| Docker | 48 scenarios over the signals of five skills, healthy output included | None yet | Docker hosts other than throwaway ones, Swarm, Docker Desktop on macOS and Windows |
| Agents | Structure, tool lists, limits | None | Model reasoning and full agent sessions |

A scenario file says `kind: simulated`. Scenarios in `tests/observability/` name the steps, evidence and conclusion that are expected, and `scripts/check_promql.py` evaluates their queries. No test checks how a model uses them. Live tests are in `tests/live/`. Call a result validated on real infrastructure only if it is in the "Real, throwaway" column.

## Run the live tests

Docker is needed, and kind, kubectl and uv for Kubernetes. The tests use their own keys and kubeconfig, never yours, and remove what they create. They do not run from an agent.

```bash
python tests/live/run_linux.py
python tests/live/run_observability.py
uv run --no-project --with boto3==1.44.13 python tests/live/run_aws_monitoring.py   # simulated AWS
python tests/live/run_kubernetes.py "$(command -v kind)"
```

The Linux host container is privileged because it runs systemd. It is reachable only on its own Docker network.

CI runs them on every pull request and weekly.

## EC2 test

`tests/live/aws/` creates throwaway hosts in eu-west-2, in their own VPC, reachable over SSH from one address. The last run was on 2026-11-29: 45 minutes, about $0.11. It is run by hand, because it needs an AWS account and costs money.

1. Copy `main.tf` to an empty folder. Set `account_id`, `client_cidr` and `public_key`. Terraform refuses any other account.
2. `terraform plan`, check the price, `terraform apply`. Hosts terminate themselves after `max_minutes`.
3. Run `setup_control.sh` and `setup_target.sh`, then `collect.py`, `check_hosts.py`, `check_ansible.py` and `collect_cluster.py` from the control host.
4. `terraform destroy`, then check that no instance, volume, key pair, security group or VPC is left.

GPU hosts need a quota for "Running On-Demand G and VT instances", which is 0 in a new account. `gpu_type` has never been applied.
