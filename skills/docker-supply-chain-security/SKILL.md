---
name: docker-supply-chain-security
description: Assess where a container image comes from and what it contains - vulnerability scans with Docker Scout, Trivy or Grype, SBOMs, BuildKit provenance and SBOM attestations, signatures with Sigstore cosign or Notation, base image verification including Docker Hardened Images, and digest pinning - and plan the move off Docker Content Trust. Use when the user asks whether an image is safe to deploy, which CVEs matter, how to generate or read an SBOM, or how to sign and verify images.
---

# Docker Supply Chain Security

Establish what an image contains, who built it, and whether that can be verified.

## When to Use
- Is this image safe to deploy, and which of its CVEs matter?
- Generate or read an SBOM, or provenance of an image
- Sign images, or verify a signature before deploying
- Choose or verify a base image, including Docker Hardened Images
- A pipeline still uses `DOCKER_CONTENT_TRUST` or `docker trust`

## When Not to Use
- How a running container is configured, use docker-security instead
- Writing the Dockerfile itself, use docker-build-strategies instead
- An image that cannot be pulled, use docker-registry-operations instead
- Dependency vulnerabilities in .NET source projects, use dotnet-dependency-management instead
- Red Hat CVE details and errata, use red-hat-cve-explainer instead

## Steps

1. **Pin the image by digest.** A scan, an SBOM or a signature describes one digest. A tag can point elsewhere tomorrow. Record `image@sha256:...` and the platform.

2. **Inventory what exists.** Check the image index for attestations, the registry for signatures, and the pipeline for scan results. Absence is a finding: an image with no provenance cannot be traced to a build.

3. **Vulnerabilities.** Use the scanner the user already runs and read its output by severity, fix availability and package. A CVE matters when the package is present in the final image, reachable, and has a fixed version or a known exploit. A VEX statement can mark a CVE not affected; treat it as a claim with an author.

4. **SBOM.** Read an attached SBOM with `imagetools inspect`, or ask the user to generate one. Use it to answer "which images contain package X at version Y".

5. **Provenance.** BuildKit adds `mode=min` provenance by default when it pushes an image with attestations. Read the builder, source repository, commit and build arguments from it. `mode=max` also records build steps, and can record build arguments: do not pass secrets as build arguments.

6. **Signatures.** Verify with the tool that signed: `cosign verify` with the expected identity and issuer for keyless signing, or with the public key; `notation verify` with a trust policy. A signature proves who signed a digest, not that the content is safe.

7. **Base image.** Find the base from provenance, labels or Scout, and compare it with the latest patched version. For Docker Hardened Images, verify their attestations as the DHI docs describe.

8. **Docker Content Trust.** DCT and the Notary v1 service at `notary.docker.io` shut down on December 8, 2026. Pipelines that set `DOCKER_CONTENT_TRUST=1` or run `docker trust` must move to cosign or Notation before then, or their pulls and pushes may fail.

9. **Report** each finding with the digest it applies to, its evidence and a proposed change: a base image bump, a rebuild, a policy, a signature check in the deploy step.

## Evidence

| Area | Commands |
|---|---|
| Digest and platforms | `docker buildx imagetools inspect <ref>`, `docker image inspect --format '{{json .RepoDigests}}' <image>` |
| Attestations | `docker buildx imagetools inspect <ref> --format '{{json .Provenance}}'`, `docker buildx imagetools inspect <ref> --format '{{json .SBOM}}'` |
| Docker Scout | `docker scout quickview <ref>`, `docker scout cves --only-severity critical,high <ref>`, `docker scout recommendations <ref>`, `docker scout sbom --format list <ref>`, `docker scout attest list <ref>` |
| Other scanners | `trivy image --severity HIGH,CRITICAL <ref>`, `grype <ref>`, `syft <ref>` |
| Signatures | `cosign verify <ref> --certificate-identity <id> --certificate-oidc-issuer <issuer>`, `cosign verify --key <key.pub> <ref>`, `notation verify <ref>`, `cosign tree <ref>` |
| History | `docker image history --no-trunc <image>`, `docker image inspect --format '{{json .Config.Labels}}' <image>` |
| DCT use | `grep -rn 'DOCKER_CONTENT_TRUST\|docker trust' .github .gitlab-ci.yml Jenkinsfile` |

## Signals

Each signal is a pattern to look for in the evidence.

| Signal | Probable cause | Check next |
|---|---|---|
| `\b(?:[1-9]\d*)C\s+\d+H`, `CRITICAL: [1-9]`, `Critical\s+[1-9]` | Critical vulnerabilities in the image | Fix versions, presence in the final stage, the base image |
| `no matching signatures`, `signature verification failed`, `no signatures found`, `none of the expected identities matched` | Signature missing or not from the expected signer | The signing step, the identity and issuer of the expected signer |
| `"Provenance":\s?null`, `"SBOM":\s?null`, `No attestation`, `no provenance` | No provenance or SBOM attached | Build flags `--provenance` and `--sbom`, an exporter that drops attestations |
| `DOCKER_CONTENT_TRUST=1`, `docker trust (?:sign\|inspect\|key)`, `notary\.docker\.io` | Depends on retired Docker Content Trust | Move to cosign or Notation before December 8, 2026 |
| `:latest\b`, `FROM [\w./-]+(?:\s\|$)` | Unpinned base or deploy reference | Pin by digest, with an update bot to move it |

## Output Format
1. **Image**: reference, digest, platforms
2. **Provenance and SBOM**: present or absent, builder, source, commit
3. **Signatures**: present, verified against which identity, or absent
4. **Vulnerabilities**: counts by severity, the ones that matter and why
5. **Changes**: proposed, each with the digest it fixes
6. **Not assessed**

## Reference Material
- [Build attestations](https://docs.docker.com/build/metadata/attestations/), [SBOM attestations](https://docs.docker.com/build/metadata/attestations/sbom/), [Provenance attestations](https://docs.docker.com/build/metadata/attestations/slsa-provenance/)
- [Docker Scout](https://docs.docker.com/scout/), [docker scout cves](https://docs.docker.com/reference/cli/docker/scout/cves/), [Data collection in Docker Scout](https://docs.docker.com/scout/deep-dive/data-handling/)
- [Docker Hardened Images](https://docs.docker.com/dhi/), [Verify a DHI](https://docs.docker.com/dhi/how-to/verify/)
- [Docker Content Trust retirement](https://docs.docker.com/retired/#docker-content-trust-dct)
- [Sigstore cosign](https://docs.sigstore.dev/cosign/verifying/verify/), [Notation](https://notaryproject.dev/docs/)

## Notes
- Docker Scout sends image metadata to Docker's platform, including environment variable names and values and label values. Do not analyze a private image whose environment holds secrets without the owner's consent.
- `docker scout push`, `repo enable`, `watch`, `vex` and `attestation add` change state. Recommend them; do not run them.
- `cosign verify` without `--certificate-identity` and `--certificate-oidc-issuer` accepts any keyless signer. Always name the expected one.
- Scanners disagree on severity and on fixed versions. Report which scanner and which database date a finding comes from.
- A clean scan means no known CVE in packages the scanner recognizes. Static binaries and copied files can be invisible to it.
- `latest` and an unpinned `FROM` make every rebuild a different supply chain.
