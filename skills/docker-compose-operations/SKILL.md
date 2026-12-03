---
name: docker-compose-operations
description: Diagnose a running or failing Docker Compose project from read-only evidence - services that never become healthy, dependency failures, services that cannot reach each other by name, missing networks and volumes, lost data after a redeploy, and safe recovery. Use when docker compose up or ps shows exited, restarting or unhealthy services, depends_on fails, or the user pastes compose ps, logs or config output.
---

# Docker Compose Operations

Diagnose a deployed Compose project and plan a safe recovery. Writing `compose.yaml` is in `docker-compose-patterns`.

## When to Use
- `docker compose up` fails, or a service exits, restarts or stays `unhealthy`
- `dependency failed to start`, or a service starts before what it needs
- Services cannot reach each other by service name
- A volume, network or secret is missing, or data vanished after a redeploy
- The user pastes `docker compose ps`, `docker compose logs` or `docker compose config` output

## When Not to Use
- Writing or reviewing `compose.yaml`, use docker-compose-patterns instead
- One container fails, outside Compose or with no link to other services, use docker-runtime-troubleshooting instead
- An image cannot be pulled, use docker-registry-operations instead
- The service runs on Kubernetes or ECS, use kubernetes-troubleshooting or aws-eks-ecs-ops instead
- Deleting volumes or tearing a project down, load docker-compose-patterns, which owns `down -v` and Compose volume deletion

## Steps

1. **Identify the project.** Project name, the files and profiles in use, the host and engine, and the Compose version. `docker compose ls` shows the projects and their files. Every command below needs the same `-p`, `-f` and `--profile` flags as the deployment, otherwise it reads another project.

2. **Render the real configuration.** `docker compose config` shows the model after interpolation, overrides and profiles. Most "Compose ignored my change" problems are a different file, an unset variable or a profile. Its output includes interpolated secrets: read it, do not quote it whole.

3. **Read the state of every service.** `docker compose ps -a` shows exit codes and health. Then follow the failing service into `docker-runtime-troubleshooting` for its own exit code, logs and health log.

4. **Walk the dependency chain.** For `dependency failed to start`, the named dependency is the real failure. Check its health check, then its own dependencies. `depends_on` without `condition: service_healthy` waits for start, not readiness.

5. **Check networking.** Services resolve each other by service name only on a shared network. Compare the `networks` of both services in the rendered config, then `docker network inspect <project>_<network>`.

6. **Check storage.** `<project>_<volume>` is the real volume name. A changed project name or directory creates new, empty volumes, which looks like data loss. Compare `docker volume ls` with the rendered config.

7. **Name the cause, confidence and fix** as in `docker-runtime-troubleshooting`. Recovery is proposed, not run. Prefer the narrowest action: `docker compose up -d <service>` for one service over a full `down` and `up`. Never propose `down -v`, `rm -v` or volume deletion without stating what data is lost, per `docker-compose-patterns`.

8. **Verify**: every service `running` and `healthy` in `docker compose ps`, and the dependent request path works.

## Evidence

| Area | Commands |
|---|---|
| Projects | `docker compose ls -a`, `docker compose version` |
| Model | `docker compose config --services`, `docker compose config --volumes`, `docker compose config --quiet`, `docker compose config` (holds interpolated secrets) |
| State | `docker compose ps -a`, `docker compose ps -a --format json` |
| Logs | `docker compose logs --since 30m --tail 200 --timestamps <service>` |
| Events | `docker events --since 1h --until 0s --filter label=com.docker.compose.project=<project>` |
| Processes | `docker compose top` |
| Images | `docker compose images` |
| Networks | `docker network ls --filter label=com.docker.compose.project=<project>`, `docker network inspect <project>_default` |
| Volumes | `docker volume ls --filter label=com.docker.compose.project=<project>`, `docker volume inspect <volume>` |

## Signals

Each signal is a pattern to look for in the evidence.

| Signal | Probable cause | Check next |
|---|---|---|
| `dependency failed to start`, `[Cc]ontainer \S+ is unhealthy`, `exited \(\d+\).*depend` | Dependency failed or never became healthy | The named dependency's health log and its own exit code |
| `depends on undefined service`, `service "[^"]+" refers to undefined`, `undefined (?:network\|volume\|secret)` | Invalid Compose model | `docker compose config --quiet`, the files and profiles actually loaded |
| `declared as external, but could not be found`, `network \S+ not found` | External network or volume missing | `docker network ls`, `docker volume ls`, the exact external name |
| `variable is not set\. Defaulting to a blank string`, `required variable \S+ is missing` | Unset interpolation variable | The `.env` file used, `--env-file`, the shell environment of the deployer |
| `is not running`, `no such service` | Wrong project, file or profile | `docker compose ls`, `-p`, `-f` and `--profile` flags of the deployment |
| `[Pp]ort is already allocated`, `address already in use` | Host port already in use | Another project or process on the port |
| `pull access denied`, `manifest unknown`, `toomanyrequests` | Image cannot be pulled | docker-registry-operations |

Runtime signals of a single service, such as OOM kills, exit codes and DNS errors, are in `docker-runtime-troubleshooting`.

## Output Format
1. **Project**: name, files, profiles, host, Compose version
2. **Service states**: one line per service with state, health and exit code
3. **Facts**, **probable cause** with confidence, **hypotheses**
4. **Recovery**: the narrowest action, what it affects, data at risk, rollback
5. **Verification**

## Reference Material
- [Control startup order](https://docs.docker.com/compose/how-tos/startup-order/)
- [Networking in Compose](https://docs.docker.com/compose/how-tos/networking/)
- [Secrets in Compose](https://docs.docker.com/compose/how-tos/use-secrets/)
- [docker compose ps](https://docs.docker.com/reference/cli/docker/compose/ps/)
- [Compose file: services](https://docs.docker.com/reference/compose-file/services/)
- `docker-compose-patterns` and `docker-destructive-guardrails`, Docker's official skills, see `docs/upstream-skills.md`

## Notes
- `docker compose config` and `docker compose ps --format json` can print secrets from `environment`. Read them, redact before quoting.
- `restart: always` hides a crash loop as `Restarting`. The exit code is in the container, not in Compose.
- `docker compose up` recreates a container when its config changed, which resets its `RestartCount` and its logs on most drivers. Collect evidence before anyone runs it.
- A bind mount from a relative path resolves against the project directory. Deploying from another directory mounts another, often empty, path.
- Compose v1 (`docker-compose`, Python) is end of life. Its errors differ; ask for `docker compose version` first.
