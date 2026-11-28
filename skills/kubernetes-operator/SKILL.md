---
name: kubernetes-operator
description: Design and build Kubernetes Operators — custom controllers that reconcile CRD state. Covers CRD design, reconcile-loop patterns, operator capability levels, and tooling choice (controller-runtime/kubebuilder, operator-sdk, metacontroller, KOPF). Use when the user is building a Kubernetes operator, designing a CRD, writing a reconcile loop, or asks about operator maturity/capability levels. Not a generic Kubernetes skill — specifically the Operator pattern.
---

# Kubernetes Operator Design

Author Operators: CRDs and controllers.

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

1. **Confirm an operator is needed.** It suits state that must be continuously enforced with domain logic. For a one-time deploy with configuration, use a Helm chart.

2. **Design the CRD:**
   - `spec` is user intent; `status` is observed state owned by the controller. Keep them separate.
   - Use standard `status.conditions` (`type`, `status`, `reason`, `message`, `lastTransitionTime`).
   - Validate at admission with OpenAPI schema and CEL where possible.
   - Plan versions (`v1alpha1`, `v1beta1`, `v1`) and conversion webhooks if they will coexist.

3. **Make reconcile idempotent and level-triggered.** Compute desired and actual state from scratch each time. Assume nothing about the event or the previous run.

4. **Handle the standard failure modes:**
   - Requeue with backoff on transient errors. Do not hot-loop on permanent ones.
   - Add finalizers for external resources (cloud, DNS), or deleting the CR orphans them.
   - Set owner references on child objects, so Kubernetes garbage-collects them.
   - Make external calls idempotent, so a retry does not create duplicates.

5. **Choose tooling by language and ecosystem:**
   - **controller-runtime/kubebuilder**: the Go standard.
   - **operator-sdk**: controller-runtime plus scaffolding and OLM integration for OperatorHub.
   - **metacontroller**: simple reconciliation expressed as a webhook.
   - **KOPF**: Python teams that do not need controller-runtime's performance.

6. **Assess the capability level honestly** (OperatorHub levels 1 to 5). Most operators should target 2 or 3. Level 5 auto-pilot needs monitoring and rollback you can trust.

## Scripts
- `scripts/capability_level_classifier.py` — takes flags for which capabilities the operator actually has and reports the highest cumulative OperatorHub level satisfied, plus what's missing for the next one. Example: `python scripts/capability_level_classifier.py --seamless-upgrades --backup-restore --failure-recovery --metrics`

## Reference Material
- Kubernetes API Conventions — `status.conditions` pattern, owner references, finalizers
- controller-runtime documentation — reconcile loop contract and testing patterns (envtest)
- OperatorHub capability levels
- Composes with chaos-engineering (operators and their reconcile loops are common chaos targets) and helm-chart-builder (packaging the operator's own deployment)

## Notes
- Don't hand-roll what `controller-runtime`'s testing package (`envtest`) already gives you for reconcile-loop testing against a real (if ephemeral) API server — mocking the Kubernetes API directly misses real admission/validation behavior.
