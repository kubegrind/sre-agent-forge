---
name: docker-development
description: Optimize Dockerfiles and docker-compose setups — multi-stage builds, layer caching, image size reduction, secret handling, and container security hardening. Use when the user wants to write or improve a Dockerfile, design docker-compose orchestration, speed up slow builds, reduce image size, or audit container security before it ships.
---

# Docker / Container Development

Write and optimize Dockerfiles and Compose setups.

## When to Use
- Writing or reviewing a Dockerfile
- Build is slow and needs layer-caching improvements
- Image is too large and needs size reduction
- Designing or debugging a docker-compose multi-service setup
- Auditing a Dockerfile/image for security before it ships

## When Not to Use
- A container built correctly is failing to schedule or crashing at runtime on Kubernetes/ECS, use kubernetes-troubleshooting or aws-eks-ecs-ops instead
- A container fails on a Docker host, use docker-runtime-troubleshooting instead; a deployed Compose project fails, use docker-compose-operations
- Reviewing how running containers are configured, use docker-security; image CVEs, SBOMs and signatures, use docker-supply-chain-security
- Packaging the resulting image's Kubernetes deployment as a Helm chart, use helm-chart-builder for the chart, this skill for the image itself
- When Docker's official `docker-build-strategies` and `docker-compose-patterns` are installed (`--group docker`), prefer them for detail; this skill is the short version

## Steps

1. **Use multi-stage builds** when a toolchain is not needed at runtime. The final stage holds no compilers, source or build caches.

2. **Order layers for caching.** Base image and OS packages first, then dependency manifests (`package.json`, `requirements.txt`, `go.mod`) and install, then source.

3. **Reduce size:**
   - Prefer `-slim`, `-alpine` or distroless after testing. Alpine's musl breaks some glibc software.
   - Combine related `RUN` commands when readability allows.
   - Clean package caches in the same `RUN` that created them. A later layer hides files without shrinking the image.

4. **Never bake secrets into layers.** A secret removed in a later layer is still in the history. Use BuildKit `--mount=type=secret` at build time and runtime injection afterward, never `ARG` or `ENV`.

5. **Harden:**
   - Set a non-root `USER` after the last `FROM`; the default is root.
   - Pin base images to a version or digest, not `latest`.
   - Install only what runtime needs.
   - Write only to mounted paths, so the orchestrator can set a read-only root filesystem.

6. **Compose for local development.** Use `depends_on` with `condition: service_healthy`, named volumes for data that must survive `down`, and a file separate from any production model.

7. **Validate.** Build, check the size, scan with Trivy or Grype, and confirm the user with `docker run --rm <image> id`.

## Reference Material
- Docker's official Dockerfile best practices guide
- BuildKit `--mount=type=secret` and `--mount=type=cache` for build-time secrets and dependency caching
- Composes with helm-chart-builder (the chart that deploys the resulting image) and aws-eks-ecs-ops/kubernetes-troubleshooting (runtime behavior of the deployed container)

## Notes
- A "removed" secret from an earlier build layer is not actually gone — treat any secret that touched a layer as compromised and rotate it; don't rely on a later `RUN rm` to fix it.
