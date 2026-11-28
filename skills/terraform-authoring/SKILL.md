---
name: terraform-authoring
description: Author new Terraform/OpenTofu modules and set up their testing and CI/CD, following production-ready patterns for module structure, naming, backend/state setup, test strategy (native tests vs Terratest), and pipeline integration (OIDC auth, plan/cost/security scanning). Use when the user is scaffolding a new module, deciding how to test Terraform, or wiring up a Terraform CI/CD pipeline, as opposed to reviewing already-written HCL.
---

# Terraform Authoring, Testing & CI/CD

Use this skill when building new Terraform/OpenTofu infrastructure from scratch: module scaffolding, test strategy, and pipeline setup. For reviewing existing HCL or a plan before apply, use terraform-review instead — the two are complementary, this one is upstream of that one.

## When to Use
- Scaffolding a new reusable module and want the right directory/naming structure
- Deciding between native Terraform tests (1.6+) and Terratest for a given module
- Setting up remote state backend (S3/DynamoDB, Azure, GCS, Terraform Cloud) for a new project
- Wiring a CI/CD pipeline for Terraform: plan-on-PR, apply-on-merge, cost estimation, security scanning
- User asks "how should I structure/test/pipeline this Terraform project"

## When Not to Use
- Reviewing already-written HCL or a plan output before merge/apply, use terraform-review instead
- Runtime troubleshooting of resources Terraform already created, use the relevant ops skill (e.g. aws-eks-ecs-ops, kubernetes-troubleshooting)
- The CI/CD pipeline already exists and the concern is cost/wall-clock efficiency rather than initial setup, use github-actions-efficiency instead
- The repo uses or should use Terragrunt for multi-environment DRY orchestration, use terragrunt-patterns for that layer once the underlying module is scaffolded here

## Steps

1. **Module structure and naming.** For publishable/reusable modules, follow `terraform-<PROVIDER>-<NAME>` naming (e.g. `terraform-aws-vpc`). Standard layout: `main.tf`, `variables.tf`, `outputs.tf`, `versions.tf`, `README.md`, plus `examples/` and `tests/` at the root. Keep root modules (environment-specific compositions) separate from reusable child modules.

2. **Inputs, outputs, and versioning.** Type every variable, set sane defaults only where safe, mark sensitive outputs `sensitive = true`. Pin `required_version` and provider version constraints with `~>`. No provider blocks inside reusable child modules — pass providers from the root.

3. **Choose a test strategy** using this decision matrix:
   - **Native Terraform tests** (`.tftest.hcl`, Terraform 1.6+) — default choice for most modules: fast, no extra dependency, good for validating plan/apply logic and variable validation rules in-language.
   - **Terratest** (Go) — when the test needs to assert on actually-provisioned infrastructure behavior (e.g. hit an endpoint, check a real AWS API response) beyond what plan/apply state exposes, or when the team already has Go tooling.
   - Either way, test both the "happy path" apply and at least one `expect_failures` / negative case (e.g. invalid variable input rejected).

4. **State backend setup.** Configure a remote backend appropriate to the cloud (S3+DynamoDB lock for AWS, azurerm for Azure, GCS for GCP, or Terraform Cloud/HCP) with encryption and versioning/locking enabled from the start — this is much harder to retrofit later. Isolate state per environment/team (separate state files or workspaces), never share one state file across unrelated teams.

5. **CI/CD pipeline.** Standard shape for GitHub Actions/GitLab CI:
   - `plan` on PR, posted as a PR comment, no auto-apply on PR
   - `apply` on merge to main, gated by required review
   - Authenticate via OIDC (AWS: `aws-actions/configure-aws-credentials` with a role, GCP: Workload Identity Federation) — no long-lived cloud credentials in CI secrets
   - Add static/security scanning (Checkov, Trivy, tfsec) and cost estimation (Infracost) as PR checks, not blocking-by-default until the team trusts the signal
   - Use a locking mechanism (e.g. Atlantis, TF Cloud runs, or a CI concurrency group) so parallel applies against the same state can't race

6. **Hand off to review.** Once the module/pipeline is scaffolded and a first real change is ready to ship, use terraform-review for the pre-apply HCL/plan review — this skill sets the foundation, that one gates each change.

## Reference Material
- The `terraform` MCP server looks up current provider and module documentation; see `mcp/catalog/terraform.md`.
- Official docs: [Terraform Language Documentation](https://developer.hashicorp.com/terraform/language), [Terraform Tests](https://developer.hashicorp.com/terraform/language/tests) (native `.tftest.hcl`), [Standard Module Structure](https://developer.hashicorp.com/terraform/language/modules/develop/structure) — authoritative for current syntax and conventions.
- `antonbabenko/terraform-skill` — source patterns for testing decision matrix, module naming/structure, and CI/CD integration in this skill.
- terraform-review (this repo) — use together for the review/gate step after authoring.

## Notes
- Don't add Terratest by default — it's a heavier dependency (Go toolchain, real cloud calls, slower CI) than most modules need. Reach for it only when native tests can't express the assertion.
- Set up remote state and locking before the first real apply, not after — migrating from local state under time pressure is a common source of state corruption.
- Prefer OIDC/workload identity over static cloud credentials in CI for any new pipeline; treat existing static-credential pipelines as a finding, not a template to copy.
