---
name: helm-chart-builder
description: Build and review Helm charts — chart scaffolding, values.yaml design, template helper patterns, dependency/subchart management, and security hardening (RBAC, network policies, pod security). Use when the user wants to create or improve a Helm chart, design a values.yaml, write template helpers, audit chart security, or run helm lint/test.
---

# Helm Chart Builder

Author and review Helm charts.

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

1. **Scaffold, then strip.** Start from `helm create`, and replace the example resources with the chart's own.

2. **Design `values.yaml`:**
   - Expose what deployers need to vary (replicas, resources, image tag, ingress host), not every manifest field. Each value is a compatibility promise.
   - Ship safe defaults: resource limits, no `latest` tag, non-root security context.
   - Comment each value. Add `values.schema.json` if the chart is published.

3. **Use helpers for anything repeated three times or more** (`_helpers.tpl`): standard labels and selectors (`app.kubernetes.io/*`), full name with overrides, common annotations.

4. **Keep templates simple:**
   - Keep `{{ if }}` and `{{ range }}` shallow. Move complex logic into a named template.
   - Use `required` with a clear message for mandatory values.
   - Quote strings YAML could coerce (`"true"`, version numbers, empty strings).

5. **Dependencies.** Pin subchart versions in `Chart.yaml`. Make optional subcharts toggleable with `condition` or `tags`. Run `helm dependency update` and commit `Chart.lock`.

6. **Security:**
   - RBAC limited to the verbs and resources the workload needs, no wildcards.
   - Default-deny network policies with explicit allows, if the cluster enforces them.
   - Non-root, `readOnlyRootFilesystem` where possible, no `privileged` or unneeded capabilities, requests and limits set.
   - Reference existing Secrets or external-secrets. Secret values in `values.yaml` stay in plaintext in `helm get values` and release history.

7. **Validate.** Run `helm lint`, run `helm template` with representative overrides and read the output, and add `helm test` hooks if useful.

## Reference Material
- Helm best practices guide (helm.sh/docs/chart_best_practices)
- Kubernetes recommended labels (`app.kubernetes.io/*`)
- Composes with kubernetes-operator (packaging an operator's deployment) and kubernetes-troubleshooting (once a chart's release is deployed and needs debugging)

## Notes
- Test `helm template` output with edge-case values (empty strings, zero replicas, missing optional sections) before assuming the templating logic is correct — most template bugs only show up at the edges of the values schema.
