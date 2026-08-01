---
name: kubernetes-operator
description: Design and build Kubernetes Operators — custom controllers that reconcile CRD state. Covers CRD design, reconcile-loop patterns, operator capability levels, and tooling choice (controller-runtime/kubebuilder, operator-sdk, metacontroller, KOPF). Use when the user is building a Kubernetes operator, designing a CRD, writing a reconcile loop, or asks about operator maturity/capability levels. Not a generic Kubernetes skill — specifically the Operator pattern.
---

# Kubernetes Operator Design

Use this skill for building Kubernetes Operators — the controller/CRD authoring side. For troubleshooting a workload an operator already manages, use kubernetes-troubleshooting instead.

## When to Use
- Designing a new Custom Resource Definition (CRD) and its schema
- Writing or reviewing a reconcile loop
- Choosing operator tooling (controller-runtime/kubebuilder, operator-sdk, metacontroller, KOPF)
- Assessing an operator's capability level (Level 1 basic install through Level 5 auto-pilot)

## When Not to Use
- Troubleshooting a running workload's pods/scheduling/networking, whether or not an operator manages it, use kubernetes-troubleshooting instead
- The operator itself is fine and the question is about the AWS-specific integration layer under EKS, use aws-eks-ecs-ops
- Packaging the operator's own deployment as a Helm chart, use helm-chart-builder for the chart itself, this skill for the operator logic

## Steps

1. **Decide if a CRD/operator is actually the right tool.** An operator is justified when there's genuine ongoing reconciliation need — a resource whose desired state must be continuously enforced against drift, with domain-specific logic beyond what a Helm chart + existing controllers can express. If the need is just "deploy this once with some config," a Helm chart is simpler and shouldn't become an operator.

2. **Design the CRD schema deliberately**:
   - `spec` describes desired state (user-editable intent), `status` describes observed state (controller-owned, never user-edited) — keep this boundary strict.
   - Use `status.conditions` (the standard Kubernetes conditions pattern: `type`, `status`, `reason`, `message`, `lastTransitionTime`) rather than ad-hoc status fields, so tooling and humans can reason about state consistently.
   - Validate as much as possible with OpenAPI schema (CEL validation rules in newer Kubernetes) rather than only in reconcile-loop code — fail fast at admission, not deep in reconciliation.
   - Version the CRD (`v1alpha1` → `v1beta1` → `v1`) with conversion webhooks planned from the start if multiple versions will coexist.

3. **Write the reconcile loop to be idempotent and level-triggered, not edge-triggered.** Every reconcile call should compute desired-vs-actual state from scratch and converge toward it — never assume it's reacting to a specific event or that the previous reconcile succeeded. This is what makes the controller safe to restart, replay, or run with dropped events.

4. **Handle the standard reconcile loop failure modes**:
   - **Requeue with backoff** on transient errors (API server hiccup, dependency not ready yet) — don't hot-loop on a permanent error.
   - **Finalizers** for any external resource the operator creates outside the cluster (cloud resources, DNS records) — without a finalizer, deleting the CR can orphan the external resource.
   - **Owner references** on every child object the operator creates, so Kubernetes garbage-collects them automatically when the parent CR is deleted.
   - **Idempotent external calls** — if the reconcile loop calls an external API, make sure a retry after a partial failure doesn't double-create resources.

5. **Choose tooling based on ecosystem and language**, not novelty:
   - **controller-runtime/kubebuilder** — the standard for Go, most mature, best documentation, what most production operators use.
   - **operator-sdk** — built on controller-runtime, adds scaffolding and Operator Lifecycle Manager (OLM) integration if publishing to OperatorHub.
   - **metacontroller** — for simpler reconciliation logic expressible as a webhook, avoids writing a full controller binary.
   - **KOPF** — Python, good fit when the team's operational tooling is already Python-based and the reconcile logic doesn't need controller-runtime's performance characteristics.

6. **Assess capability level honestly** (OperatorHub's 5-level model): Level 1 (basic install) through Level 5 (auto-pilot: auto-scaling, auto-healing, auto-tuning). Most operators should target Level 2-3 (seamless upgrades, full lifecycle) — don't over-engineer toward Level 5 auto-pilot behavior the operational maturity doesn't yet support monitoring/rolling back safely.

## Scripts
- `scripts/capability_level_classifier.py` (stdlib only) — takes flags for which capabilities the operator actually has and reports the highest cumulative OperatorHub level satisfied, plus what's missing for the next one. Example: `python scripts/capability_level_classifier.py --seamless-upgrades --backup-restore --failure-recovery --metrics`

## Reference Material
- Kubernetes API Conventions — `status.conditions` pattern, owner references, finalizers
- controller-runtime documentation — reconcile loop contract and testing patterns (envtest)
- OperatorHub capability levels
- Composes with chaos-engineering (operators and their reconcile loops are common chaos targets) and helm-chart-builder (packaging the operator's own deployment)

## Notes
- A non-idempotent reconcile loop is the most common operator bug — it works in testing (single clean run) and breaks in production (concurrent reconciles, restarts, replayed events).
- Missing finalizers on externally-provisioned resources is a common source of orphaned cloud resources after a CR is deleted — check this explicitly in any operator review.
- Don't hand-roll what `controller-runtime`'s testing package (`envtest`) already gives you for reconcile-loop testing against a real (if ephemeral) API server — mocking the Kubernetes API directly misses real admission/validation behavior.
