# Testing

Three kinds of test, and they prove different things.

- **Simulated**: invented evidence or a stub. Proves that guides, scripts and limits behave as written. Proves nothing about a real system.
- **Real, throwaway**: a real host, cluster or tool, created for the test and deleted afterwards.
- **Production-like**: your own systems. Not done by this repository.

| Area | Simulated | Real, throwaway | Not validated |
|---|---|---|---|
| Linux hosts | 8 scenarios | Debian with systemd over SSH: reads, denials, host key check, redaction, a full filesystem, a failed service, and no change on the host | Other distributions, PCP, load, hardware faults, production hosts |
| Kubernetes | `kubernetes-mcp` unit tests | kind cluster with the shipped RBAC: reads, RBAC denials, redaction, crash logs | Managed clusters, metrics server, scale |
| Ansible | 7 scenarios | `ansible-core`: undefined variable, invalid module, failed task, non-idempotent task, healthy run | Roles and collections, privilege escalation and destructive tasks, remote hosts |
| AAP | Pinned server with a stub gateway: every tool, write calls, tokens | None | Real AAP, skills against real data, RBAC of Platform Auditor |
| GPU | 8 scenarios | None. The scheduler's answer to a GPU request on a cluster without GPUs is real | Drivers, device plugin, GPU Operator, DCGM, CUDA, Xid errors |
| Run:ai | None | None | Everything. The skills are [guidance only](upstream-skills.md#runai) |
| NVIDIA Dynamo | None | None | Everything |
| Azure | Tool lists of the servers, without signing in | None | Any subscription |
| Agents | Structure, tool lists, limits | None | Model reasoning and full agent sessions |

A scenario file says `kind: simulated`. Live tests are in `tests/live/`. Call a result validated on real infrastructure only if it is in the "Real, throwaway" column.

## Run the live tests

Docker is needed, and kind, kubectl and uv for Kubernetes. The tests use their own keys and kubeconfig, never yours, and remove what they create. They do not run from an agent.

```bash
python tests/live/run_linux.py
python tests/live/run_kubernetes.py "$(command -v kind)"
```

The Linux host container is privileged because it runs systemd. It is reachable only on its own Docker network.

CI runs both on every pull request and weekly.
