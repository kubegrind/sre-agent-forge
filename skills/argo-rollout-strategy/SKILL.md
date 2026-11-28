---
name: argo-rollout-strategy
description: Review and design ArgoCD GitOps sync configuration and Argo Rollouts progressive delivery strategies, including blue-green and canary deployments, sync policy, selfHeal behavior, and health checks. Use this whenever the user asks about ArgoCD sync status, out of sync applications, rollout stuck in progress, canary or blue-green deployment design, or GitOps drift.
---

# ArgoCD and Argo Rollouts Strategy

Use this skill for anything involving ArgoCD application sync state or Argo Rollouts progressive delivery.

## When to Use
- ArgoCD application shows OutOfSync or Degraded and the user wants to know why
- User is designing a blue-green or canary rollout strategy
- User asks about sync policy, selfHeal, or automated pruning behavior
- Rollout is stuck in progress and not promoting or aborting

## When Not to Use
- Underlying pod is crashing for reasons unrelated to the rollout mechanism itself, use kubernetes-troubleshooting instead
- Question is about the Terraform that provisions the cluster ArgoCD runs on, use terraform-review instead
- A stuck/aborted rollout has caused a user-facing outage needing formal triage and a postmortem, use incident-response for that framework alongside this skill's rollout-specific diagnosis
- Progressive delivery via code-level feature flags rather than traffic-shifting/canary analysis, use feature-flags-architect instead — the two compose but operate at different layers

## Steps

1. **Sync status triage.**
   - `argocd app get <app>` to see sync status, health status, and the diff between desired and live state
   - OutOfSync means git and cluster differ, Degraded means a resource failed its health check, distinguish these before proposing a fix
   - Check `resources` section for which specific object is drifted

2. **selfHeal and automated sync review.**
   - Confirm whether `automated.selfHeal` is intentionally on or off, teams sometimes disable it deliberately to avoid conflicts with Argo Rollouts controller managing replica counts directly, note this is a valid pattern, not a bug
   - If selfHeal is on and fighting with an HPA or the Rollouts controller over replica count, that is the likely cause of sync flapping

3. **Rollout strategy design.**
   - Blue-green: confirm `activeService` and `previewService` are correctly split, confirm `autoPromotionEnabled` matches whether manual approval is wanted, confirm `scaleDownDelaySeconds` gives enough soak time before the old version is scaled down
   - Canary: confirm step weights and pauses make sense for the traffic volume, confirm analysis templates reference real metrics providers (Prometheus, Datadog), confirm `abortScaleDownDelaySeconds` is set so a failed canary does not leave orphaned pods

4. **Stuck rollout diagnosis.**
   - `kubectl argo rollouts get rollout <name>` to see current step and replica state
   - Check analysis run status, a stuck AnalysisRun usually means the metrics query is failing or the success condition is unreachable
   - Check if a manual promotion gate is waiting on human action, `kubectl argo rollouts promote <name>`

5. **Health check configuration.**
   - Confirm readiness gates align with what the rollout controller uses to judge pod health
   - Confirm ArgoCD's own resource health checks are not misreporting a rollout as Healthy prematurely during a canary step

6. **Multi-cluster or app-of-apps considerations.**
   - Confirm the app-of-apps pattern correctly generates child applications per cluster or environment
   - Confirm sync waves are set correctly when there are ordering dependencies (CRDs before the resources that use them)

## Output Format

State whether the issue is a sync problem, a health check problem, or a rollout strategy problem, these have different fixes. Give the exact argocd or kubectl command to confirm root cause, then the manifest or Application spec change needed.

## Reference Material
- The `argocd` MCP server (read-only mode) reports application sync and health state; see `mcp/catalog/argocd.md`. Argo Rollouts resources are not covered by `kubernetes-mcp`.
- Official docs: [Argo CD Documentation](https://argo-cd.readthedocs.io/) (sync policy, health checks, app-of-apps), [Argo Rollouts Documentation](https://argo-rollouts.readthedocs.io/) (canary/blue-green strategy, analysis templates) — authoritative for current CRD fields, which both projects evolve across releases.

## Notes
- Do not assume selfHeal should always be on, deliberate omission to avoid conflicts with Argo Rollouts is a legitimate documented pattern
- Be explicit about the difference between OutOfSync (git vs cluster diff) and Degraded (resource failing health checks), these get conflated often
- Cite exact Application or Rollout spec fields, do not give generic ArgoCD advice
