---
name: helm-chart-builder
description: Build and review Helm charts — chart scaffolding, values.yaml design, template helper patterns, dependency/subchart management, and security hardening (RBAC, network policies, pod security). Use when the user wants to create or improve a Helm chart, design a values.yaml, write template helpers, audit chart security, or run helm lint/test.
---

# Helm Chart Builder

Use this skill for authoring and reviewing Helm charts — packaging Kubernetes manifests for reuse and release, as opposed to troubleshooting an already-deployed workload (kubernetes-troubleshooting) or building a controller (kubernetes-operator).

## When to Use
- Creating a new Helm chart or scaffolding one for an existing set of manifests
- Designing or reviewing a `values.yaml` schema
- Writing template helpers (`_helpers.tpl`) or fixing template logic
- Managing chart dependencies/subcharts
- Auditing a chart for security (RBAC scope, network policies, pod security context)
- Running/interpreting `helm lint` or `helm test`

## When Not to Use
- The chart is fine and a deployed release is misbehaving (crashing pods, failed rollout), use kubernetes-troubleshooting instead
- Packaging a Kubernetes Operator's own controller logic, use kubernetes-operator for the controller, this skill for the chart that deploys it
- The underlying infrastructure (cluster, node groups, IAM) rather than the workload chart, use aws-iac-cdk-cloudformation or terraform-authoring

## Steps

1. **Scaffold with intent, not `helm create`'s defaults left untouched.** Start from `helm create` for structure, but strip the example webapp resources and replace with the chart's actual resources — a chart shipping unused boilerplate templates is a common review finding.

2. **Design `values.yaml` for the actual configuration surface**, not maximal flexibility:
   - Expose what deployers genuinely need to vary (replica count, resource limits, image tag, ingress host) — don't expose every field of every manifest as a value, it makes the chart hard to reason about and every added value is a compatibility surface to maintain.
   - Set sensible, safe-by-default values (resource limits present, not `latest` image tag, security context non-root) so a deployer who changes nothing still gets a reasonable deployment.
   - Document every value with a comment in `values.yaml` and mirror the schema in `values.schema.json` if the chart is published — schema validation catches bad input before template rendering fails cryptically.

3. **Write template helpers for anything repeated 3+ times** (`_helpers.tpl`): standard labels/selectors (`app.kubernetes.io/name`, `.../instance`, `.../managed-by`), a chart fullname helper respecting name overrides, common annotations. Don't inline the same label block in every template — one helper edit should update every resource.

4. **Template logic discipline**:
   - Keep `{{ if }}`/`{{ range }}` blocks shallow — deeply nested conditional templating is where charts become unreadable and untestable. Extract complex logic into a named template rather than inlining.
   - Use `required` for values that must be set, with a clear error message, rather than letting a missing value produce a broken manifest silently.
   - Quote string values that could be ambiguous YAML (`"true"`, version numbers, empty strings) explicitly — a common bug class is YAML type coercion turning a version string into a number.

5. **Dependency/subchart management.** Pin subchart versions in `Chart.yaml`'s `dependencies` block (no floating ranges for anything not explicitly meant to float). Use `condition`/`tags` to make optional subcharts (e.g. a bundled Redis) toggleable without forking the chart. Run `helm dependency update` and commit the resulting `Chart.lock`, don't leave dependency resolution to whoever deploys.

6. **Security hardening pass**:
   - RBAC: `Role`/`ClusterRole` scoped to exactly the verbs/resources the chart's workload needs — no wildcard rules copied from a tutorial.
   - Network policies: default-deny with explicit allow rules for the chart's actual traffic pattern, if the cluster enforces them.
   - Pod security: non-root `securityContext`, `readOnlyRootFilesystem` where the workload allows it, no `privileged` or unnecessary capabilities, resource requests/limits set.
   - Secrets: chart should reference existing Secrets (or an external-secrets pattern) rather than templating secret values directly into rendered YAML from `values.yaml`, which lands plaintext in `helm get values`/release history.

7. **Validate before shipping.** `helm lint` for structural issues, `helm template` with representative value overrides to inspect actual rendered output (not just the defaults), and `helm test` hooks for post-install smoke checks if the chart warrants them.

## Reference Material
- Helm best practices guide (helm.sh/docs/chart_best_practices)
- Kubernetes recommended labels (`app.kubernetes.io/*`)
- Composes with kubernetes-operator (packaging an operator's deployment) and kubernetes-troubleshooting (once a chart's release is deployed and needs debugging)

## Notes
- `helm get values` and release history retain rendered values indefinitely — never template a raw secret value into a chart; reference a Kubernetes Secret object instead.
- A chart with no resource requests/limits in its default values is a footgun for whoever deploys it without reading closely — always ship safe defaults.
- Test `helm template` output with edge-case values (empty strings, zero replicas, missing optional sections) before assuming the templating logic is correct — most template bugs only show up at the edges of the values schema.
