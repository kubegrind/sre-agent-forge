---
name: docker-development
description: Optimize Dockerfiles and docker-compose setups — multi-stage builds, layer caching, image size reduction, secret handling, and container security hardening. Use when the user wants to write or improve a Dockerfile, design docker-compose orchestration, speed up slow builds, reduce image size, or audit container security before it ships.
---

# Docker / Container Development

Use this skill for authoring and optimizing Dockerfiles and docker-compose setups, as opposed to runtime troubleshooting of already-running containers on a specific platform (aws-eks-ecs-ops, kubernetes-troubleshooting).

## When to Use
- Writing or reviewing a Dockerfile
- Build is slow and needs layer-caching improvements
- Image is too large and needs size reduction
- Designing or debugging a docker-compose multi-service setup
- Auditing a Dockerfile/image for security before it ships

## When Not to Use
- A container built correctly is failing to schedule or crashing at runtime on Kubernetes/ECS, use kubernetes-troubleshooting or aws-eks-ecs-ops instead
- Packaging the resulting image's Kubernetes deployment as a Helm chart, use helm-chart-builder for the chart, this skill for the image itself

## Steps

1. **Multi-stage builds by default** for anything compiled or with a build toolchain the runtime image doesn't need (Node build step, Go compiler, .NET SDK vs runtime). The final stage should contain only what's needed to run — no compilers, no source, no build caches. This is the single highest-leverage change for both image size and attack surface.

2. **Order layers for cache efficiency**: least-frequently-changing instructions first (base image, OS packages, dependency manifests + install), most-frequently-changing last (application source, final `COPY`). Copying dependency manifests (`package.json`, `requirements.txt`, `go.mod`) and installing before copying the rest of the source is the standard pattern — it means a source-only change doesn't invalidate the dependency-install layer.

3. **Reduce image size deliberately**:
   - Prefer minimal base images (`-slim`, `-alpine`, or distroless) once compatibility is confirmed — but verify the app's actual runtime needs (glibc vs musl differences with Alpine have broken real deployments; test, don't assume).
   - Combine related `RUN` commands with `&&` where it reduces layer count meaningfully, but don't sacrifice readability chasing marginal layer-count reduction — multi-stage builds matter far more than layer count.
   - Clean up package manager caches in the same `RUN` layer they were created in (`apt-get clean && rm -rf /var/lib/apt/lists/*` in the same instruction, not a later one — a later layer doesn't shrink the image, it just hides the files).

4. **Never bake secrets into layers.** A secret used during build (private registry credential, build-time API key) and then "removed" in a later layer is still present in the image's layer history and extractable. Use Docker's `--mount=type=secret` BuildKit feature for build-time secrets, and runtime secret injection (env vars from a secret manager, mounted files) for anything the running container needs — never `ARG`/`ENV` for actual secrets.

5. **Security hardening**:
   - Run as a non-root `USER` — a Dockerfile with no `USER` directive after the last `FROM` runs as root by default.
   - Pin base image tags to a specific version or digest, not `latest` — mutable tags are a supply-chain risk and make builds non-reproducible.
   - Minimize installed packages to what's actually needed at runtime — every package is attack surface.
   - Set `readOnlyRootFilesystem`-compatible behavior where feasible (app writes only to explicitly mounted/writable paths), even though that flag itself is set at the orchestrator level, not in the Dockerfile.

6. **docker-compose for local/dev orchestration**: define explicit service dependencies (`depends_on` with `condition: service_healthy` where the app needs a dependency actually ready, not just started), use named volumes for anything that needs to persist across `down`/`up`, and keep compose files environment-specific (a dev compose file with debug ports/volumes should not be the same file used to model production).

7. **Validate before shipping**: build the image and check final size against expectation, run a quick container security scan (Trivy, Grype, or equivalent) against the built image, and confirm the container actually runs as the intended non-root user (`docker run --rm <image> id`).

## Reference Material
- Docker's official Dockerfile best practices guide
- BuildKit `--mount=type=secret` and `--mount=type=cache` for build-time secrets and dependency caching
- Composes with helm-chart-builder (the chart that deploys the resulting image) and aws-eks-ecs-ops/kubernetes-troubleshooting (runtime behavior of the deployed container)

## Notes
- A "removed" secret from an earlier build layer is not actually gone — treat any secret that touched a layer as compromised and rotate it; don't rely on a later `RUN rm` to fix it.
- `latest` tags and unpinned base images are the most common source of "worked yesterday, broken today" build failures — pin explicitly.
- Check glibc/musl and other Alpine-specific compatibility assumptions before switching a working `-slim` image to `-alpine` purely for size — the size win isn't worth a hard-to-diagnose runtime break.
