---
name: docker-registry-operations
description: Diagnose image pull and push failures against Docker Hub and private registries such as Amazon ECR, Azure Container Registry, GitHub Container Registry and Harbor - authentication and expired tokens, missing tags and manifests, wrong platform, pull rate limits, TLS and proxy errors, and registry outages - and choose safe tagging and pinning. Use when docker pull or push fails, a container is stuck on an image, or the user asks how to tag, pin or promote images.
---

# Docker Registry Operations

Find why an image cannot be pulled or pushed, and keep tags and digests trustworthy.

## When to Use
- `docker pull`, `docker push` or `docker login` fails
- A container, Compose service or CI job cannot start because of its image
- `toomanyrequests`, `manifest unknown`, `unauthorized`, `denied` or a TLS error
- The image on a host is not the one the user expected
- Choosing tags, digests and promotion between registries

## When Not to Use
- The image pulls but the container fails, use docker-runtime-troubleshooting instead
- A Kubernetes pod is in `ImagePullBackOff`, use kubernetes-troubleshooting first; it links here for the registry part
- An EKS node or ECS task cannot pull from ECR because of IAM, VPC endpoints or the task execution role, use aws-eks-ecs-ops instead
- AKS cannot pull from ACR, use aks-troubleshooting instead
- Signing, SBOMs or vulnerability scans, use docker-supply-chain-security instead

## Steps

1. **Pin the reference.** Registry host, repository, tag or digest, and the platform of the host. `nginx` means `docker.io/library/nginx:latest`. Most failures are a different reference than the user thinks.

2. **Read the exact error.** Pull errors come from one of four layers, and each needs a different fix:
   - **Name**: DNS, proxy or TLS to the registry host
   - **Auth**: no credential, an expired token, or a credential helper that fails
   - **Authorization**: the identity exists but cannot read or write this repository
   - **Content**: the tag, the manifest or the platform does not exist, or a limit applies

3. **Check the credential that the engine uses**, without printing it. `docker login` writes to `~/.docker/config.json` of the user who runs the client. A credential helper or `credsStore` holds the secret instead of the file. Ask which helper is configured, never ask for the token.

4. **Check the content.** `docker buildx imagetools inspect <ref>` lists the platforms and digest of a remote image without pulling it. A missing platform gives `no matching manifest`.

5. **For Docker Hub limits**, read the rate limit headers as described in Docker's [pull usage page](https://docs.docker.com/docker-hub/usage/pulls/). Unauthenticated pulls are counted per IPv4 address or IPv6 /64. A NAT gateway shares one count among all hosts behind it.

6. **For cloud registries**, the token is short-lived. An ECR authorization token lasts 12 hours. The token that `az acr login` uses lasts 3 hours. A pull that worked yesterday and fails today with `no basic auth credentials` or `unauthorized` is usually an expired token or a broken helper, not a permission change.

7. **Name the cause, confidence and fix.** The fix is a login, a credential helper, a tag, a platform, a mirror or a permission. Do not suggest `--insecure-registry`, disabling TLS verification or a public repository as a fix.

8. **Verify**: `docker buildx imagetools inspect` or a pull of the exact digest succeeds from the affected host.

## Evidence

| Area | Commands |
|---|---|
| Reference | `docker image inspect --format '{{json .RepoTags}} {{json .RepoDigests}} {{.Architecture}}' <image>`, `docker inspect --format '{{.Config.Image}} {{.Image}}' <container>` |
| Remote content | `docker buildx imagetools inspect <ref>`, `docker manifest inspect <ref>` |
| Engine | `docker info --format '{{json .RegistryConfig}}'`, `docker info --format '{{.HTTPProxy}} {{.HTTPSProxy}} {{.NoProxy}}'` |
| Client auth | `docker context show`, `jq '{credsStore, credHelpers, auths: (.auths \| keys)}' ~/.docker/config.json` (names only, never the values) |
| Name and TLS | `getent hosts <registry>`, `curl -sS -o /dev/null -w '%{http_code}\n' https://<registry>/v2/` (401 is a healthy answer), `ls /etc/docker/certs.d/` |
| Daemon log | `journalctl -u docker --since "1 hour ago" --no-pager` |
| ECR | `aws ecr describe-repositories --repository-names <name>`, `aws ecr describe-images --repository-name <name> --image-ids imageTag=<tag>` |
| ACR | `az acr show --name <registry> --query loginServer`, `az acr repository show-tags --name <registry> --repository <repo>` |

## Signals

Each signal is a pattern to look for in the evidence.

| Signal | Probable cause | Check next |
|---|---|---|
| `toomanyrequests`, `reached your (?:unauthenticated )?pull rate limit` | Docker Hub pull rate limit | Authenticated pulls, a mirror or a cache, the shared NAT address |
| `pull access denied`, `repository does not exist or may require 'docker login'` | Repository missing or private | The exact name and namespace, then login to that registry |
| `manifest unknown`, `manifest for \S+ not found` | Tag or digest does not exist | `imagetools inspect`, the tags in the registry, a deleted or retagged image |
| `no matching manifest for`, `does not match the specified platform` | Image not built for this platform | The platforms of the image and the host architecture |
| `unauthorized: authentication required`, `unauthorized: incorrect username or password`, `no basic auth credentials`, `authorization token has expired` | Missing or expired registry credential | The configured helper, the token lifetime, the user that runs the client |
| `denied: requested access to the resource is denied`, `insufficient_scope` | Identity lacks permission on the repository | The repository policy or role of that identity |
| `docker-credential-\S+.*(?:not found\|executable file)`, `error getting credentials` | Credential helper broken or missing | `credsStore` and `credHelpers` against what is installed |
| `x509: certificate signed by unknown authority`, `tls: failed to verify certificate`, `server gave HTTP response to HTTPS client` | TLS trust or protocol mismatch | The CA in `/etc/docker/certs.d/<registry>/`, a TLS-intercepting proxy |
| `TLS handshake timeout`, `request canceled while waiting for connection`, `dial tcp.*(?:i/o timeout\|connection refused)` | Registry unreachable | DNS, proxy settings of the daemon, firewall, the registry status page |

## Output Format
1. **Reference**: registry, repository, tag, digest, host platform
2. **Layer**: name, auth, authorization or content, with the error line
3. **Probable cause** and confidence, **hypotheses**
4. **Fix**: who runs it, with which identity, and the risk
5. **Verification**

## Reference Material
- [docker login](https://docs.docker.com/reference/cli/docker/login/) and credential helpers
- [Docker Hub pull usage and limits](https://docs.docker.com/docker-hub/usage/pulls/)
- [docker buildx imagetools inspect](https://docs.docker.com/reference/cli/docker/buildx/imagetools/inspect/)
- [Amazon ECR private registry authentication](https://docs.aws.amazon.com/AmazonECR/latest/userguide/registry_auth.html)
- [Azure Container Registry authentication](https://learn.microsoft.com/en-us/azure/container-registry/container-registry-authentication)

## Notes
- Pin production images by digest, `image@sha256:...`. A tag can be moved, and the same tag on two hosts can be two images.
- Never print or ask for `~/.docker/config.json` contents, tokens or helper output. `docker login` output and `jq .auths` without `keys` expose credentials.
- Docker Hub counts a pull per manifest downloaded, one per architecture for a multi-arch image. Version checks do not count. While limited, avoid repeated test pulls; read the limit headers with a HEAD request as the docs show.
- The daemon, not the client, pulls. Proxy settings and CA files must be on the daemon side; `HTTPS_PROXY` in the user's shell does not apply.
