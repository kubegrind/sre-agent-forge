# Docker

`docker-sre` investigates containers and Compose projects on a Docker engine, reviews Dockerfiles
and Compose files, and checks container security settings. It reads through `docker-mcp`, a
read-only server of this repository behind a socket proxy, and changes nothing.

```mermaid
flowchart LR
    A[docker-sre] -->|stdio| M[docker-mcp]
    M -->|GET allowlist| P[socket proxy]
    P -->|GET allowlist| S[(Docker socket)]
    A -. skills .-> K[runtime, Compose, registry,<br/>security, supply chain]
    A -->|proposed fix| H{Human approves}
```

## Quick start

1. Install Docker's official skills:

   ```bash
   python scripts/install_skills.py --group docker
   ```

2. Start the read-only proxy. The server never gets the socket:

   ```bash
   cd mcp/custom/docker-mcp/deploy
   DOCKER_SOCKET_GID=$(stat -c %g /var/run/docker.sock) docker compose -f socket-proxy.compose.yaml up -d
   ```

   On Docker Desktop, use `DOCKER_SOCKET_GID=0`.

3. Add the server to Claude Code from the repository root:

   ```bash
   claude mcp add docker-mcp --env DOCKER_MCP_HOST=tcp://127.0.0.1:23750 -- \
     uv --directory "$PWD/mcp/custom/docker-mcp" run --locked --no-dev docker-mcp
   ```

   Or copy the entries of [docker-mcp.example.json](../mcp/configs/docker-mcp.example.json) into
   `.mcp.json` and set the variables of
   [docker-environment.example](../mcp/configs/docker-environment.example). `docker-docs` is
   optional: it sends search queries to Docker.

4. Restart Claude Code, check `/mcp`, then:

   ```
   Use the docker-sre agent: the api container keeps restarting since 10:00
   ```

Without the server, the agent works from output you paste.

## What it covers

| Question | Skill | Source |
|---|---|---|
| Why does this container exit, restart, run out of memory, fail its health check, or not reach something? | `docker-runtime-troubleshooting` | Original |
| Why does this Compose project not come up? | `docker-compose-operations` | Original |
| Why does this pull or push fail? | `docker-registry-operations` | Original |
| Is this container or host configured safely? | `docker-security` | Original |
| Is this image trustworthy: CVEs, SBOM, provenance, signatures? | `docker-supply-chain-security` | Original |
| Is this Dockerfile good? | `docker-build-strategies` | Docker, upstream |
| Is this `compose.yaml` good? | `docker-compose-patterns` | Docker, upstream |
| May I delete, prune, stop or kill this? | `docker-destructive-guardrails` | Docker, upstream |
| What do Docker's docs say? | `docker-docs` | Docker, upstream |
| A short Dockerfile and Compose guide | `docker-development` | Adapted |

## Examples

```
Use the docker-sre agent: the worker container exited at 09:14 and does not come back
@agent-docker-sre review compose.yaml and tell me why app starts before db is ready
@agent-docker-sre is anything on this host running privileged or with the Docker socket?
Why does docker pull fail with "toomanyrequests" on our CI runners?
/docker-supply-chain-security what do I need to stop using DOCKER_CONTENT_TRUST?
```

A typical investigation of a restart loop:

1. `list_containers` finds `worker` in `Restarting (137)`.
2. `inspect_container` shows `OOMKilled: true`, `ExitCode: 137`, `Memory: 268435456` and 41 restarts.
3. `get_events` shows `oom` and `die` every few minutes since 09:02, after the deploy at 09:00.
4. `get_container_logs` shows the job loading a batch just before each kill.
5. `get_container_stats` of a running instance shows memory at 96% of the limit, and `limit_set: true`.
6. The skill's Signals table classifies the evidence as "Container memory limit reached".
7. The report proposes a higher limit or a smaller batch, with rollback, and does not apply it.

## Sample report

This report was written from a throwaway container, `smoke-oom`, created while `docker-mcp` was
built: busybox with a 16 MiB limit, told to buffer 200 MB. The values are what `docker-mcp` and
the engine returned. The container served nobody.

> **1. Summary.** Container `smoke-oom` was killed by the kernel two seconds after it started,
> because it reached its 16 MiB memory limit. Probable cause: the workload needs more memory than
> its limit. Confidence: high.
>
> **2. Scope.** Docker Desktop, Engine 29.8.2, cgroup v2. Image `busybox:1.37@sha256:a7dbc319…`.
> 15:35:55 to 15:35:58 UTC on 2026-12-03.
>
> **3. Verified facts.**
> - `inspect_container`: `State.OOMKilled: true`, `ExitCode: 137`, `StartedAt 15:35:55.490Z`,
>   `FinishedAt 15:35:57.852Z`
> - `inspect_container`: `HostConfig.Memory: 16777216`, `MemorySwap: 16777216`
> - Engine events: `container oom` at 15:35:57.820Z
> - `inspect_container`: command `sleep 2; head -c 200m /dev/zero | tail`; `tail` holds its input
>   in memory
>
> **4. Assumptions.** None needed for the cause. How much memory the workload really needs is
> not measured.
>
> **5. Probable cause.** Trigger: the command reads 200 MB. Mechanism: the cgroup memory limit of
> 16 MiB, without swap, makes the kernel kill the process. Symptom: exit 137, `OOMKilled`. High:
> the engine records the OOM kill, and the timing fits.
>
> **6. Hypotheses not excluded.** Host memory pressure, unlikely: the limit is 16 MiB on a host
> with 16 GB, and no other container was killed. Check: the host kernel log at 15:35:57.
>
> **7. Remediation, for approval. Not applied.** Raise the limit to the measured peak plus
> headroom (`--memory`, or `mem_limit` in Compose), or make the job stream instead of buffering.
> Risk: a higher limit lets the container take memory from neighbors. Rollback: redeploy with the
> previous limit. Runs as: the deployer.
>
> **8. Verification.** No `oom` events for the container over one full job cycle;
> `get_container_stats` memory below 80% of the new limit.
>
> **9. Not assessed.** The host's own memory pressure; other containers on the host.

## Security

- **The socket stays with the proxy.** Access to the Docker socket is root on the host, for reads
  too. The proxy allows `GET` on fourteen read paths and `HEAD /_ping`; everything else gets 403
  or 405, checked against a real engine by `tests/live/run_docker.py`.
- **The server checks again.** Its own allowlist refuses `exec`, `attach`, `archive`, `export`,
  image `get`, swarm objects, plugins, streaming calls and every write, even behind a proxy that
  allows more.
- **No secret values.** Environment variable values, label values other than Compose's, and log
  driver options are never returned. Logs, health output, commands and image history are redacted
  on a best-effort basis.
- **No shell.** `docker-sre` has no `Bash`, `Edit` or `Write`; the validator enforces it. It
  proposes changes; a human applies them after `docker-destructive-guardrails`.
- **Audit.** Each call is logged with tool, arguments, outcome and duration.
- **Docs search leaves the network.** `docker-docs` sends queries to Docker. Keep private names
  and logs out of them.

The server's own model and limits: [docker-mcp README](../mcp/custom/docker-mcp/README.md#security-model).

## Integrations

| Integration | State here | Why |
|---|---|---|
| Docker Engine API | `docker-mcp`, read-only, through the proxy | No Docker-published server inspects an engine |
| Docker docs search | Configured, optional | Official, one read-only tool |
| Docker Hub MCP | Documented, not configured | Write tools, no read-only switch or annotations, stale image. See [catalog](../mcp/catalog/docker.md) |
| Docker MCP Gateway | Documented, not configured | Hides server names, so agent tool lists cannot be checked |
| Docker Scout | Commands in `docker-supply-chain-security`, run by the user | No MCP server. Scout uploads image metadata, including environment values |
| Azure Container Registry | `acr_registry_list`, `acr_registry_repository_list` through the `azure` server | Read-only tools of the pinned Azure server |
| Amazon ECR | Commands and errors in `docker-registry-operations` | AWS publishes no ECR MCP server; `awslabs/mcp` has ECS and EKS servers |

## Tested compatibility

| Component | Tested | Not tested |
|---|---|---|
| Docker Engine | 29.8.2 (API 1.56) on Docker Desktop for Windows, by hand | Older engines; the server needs API 1.40 or later. Linux hosts outside CI, rootless engines |
| Compose | v2 on the same engine | Compose v1, which is end of life |
| Socket proxy | wollomatic/socket-proxy 1.14.0, pinned by digest | Other proxies |
| cgroup | v2 | v1: `get_container_stats` reads both field names, untested on v1 |
| Python | 3.14 by hand; the CI matrix runs 3.11 and 3.13 | |
| Clients | MCP Python SDK client in the tests | A full Claude Code session with the agent |

What each test proves is in [testing.md](testing.md).

## Known limitations

- Nothing about model behavior is tested: the tests check the server, the skills' signals and the
  proxy, not how an agent reasons with them.
- One engine per server. Several hosts need one proxy and one server entry each, with different
  names, which agents do not list.
- The proxy returns raw API answers, including environment values, to any local process that
  reaches its port.
- Swarm services, Docker Desktop settings, build history and Docker Scout results are not readable
  by a tool.
- Disk exhaustion of the Docker data root, the host OOM killer and remote log drivers were not
  reproduced.
- Redaction is best effort, and names, addresses and mount paths are returned as they are.
- Docker Content Trust and Notary v1 shut down on December 8, 2026. The supply chain skill covers
  moving to cosign or Notation; nothing here signs images.

## Next steps

- A Linux CI run of the live test with a rootless engine.
- A read-only Docker Hub integration once Docker publishes one with read-only annotations.
- Engine selection for several hosts, if the agent needs to compare them.
