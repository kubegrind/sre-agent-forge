---
name: terragrunt-patterns
description: Design and review Terragrunt configurations for DRY multi-environment Terraform — stacks/units, dependency blocks, remote state generation, and run-all orchestration. Use when the user is setting up or restructuring a Terragrunt-managed repo, has duplicated Terraform config across environments that should be DRY, or is debugging a Terragrunt dependency/run-all issue.
---

# Terragrunt Patterns

Use this skill for Terragrunt-specific orchestration on top of Terraform — keeping multi-environment configuration DRY and managing inter-module dependencies — as opposed to the underlying Terraform module content itself (terraform-authoring/terraform-review cover that).

## When to Use
- Setting up a new Terragrunt-managed repo or restructuring an existing one
- Terraform configuration is duplicated across environments (dev/staging/prod) and should be DRY
- Debugging a Terragrunt `dependency`/`dependencies` block or `run-all` ordering issue
- Reviewing remote state configuration generated via Terragrunt

## When Not to Use
- The content of the Terraform module itself (resource design, variable typing), use terraform-authoring or terraform-review instead — this skill is the orchestration layer above the module
- The repo doesn't use Terragrunt at all (plain Terraform workspaces or separate state files per environment), those patterns belong to terraform-authoring instead

## Steps

1. **Structure by environment and component, not ad hoc.** Standard layout: `<env>/<region>/<component>/terragrunt.hcl`, with a root `terragrunt.hcl` holding shared config (remote state backend, provider generation, common inputs) that child `terragrunt.hcl` files inherit via `include`. If environments have diverged into copy-pasted directories with no `include` chain, that's the DRY violation this skill exists to fix.

2. **Generate remote state and provider blocks from the root config**, not per-component. Use `remote_state` with `generate` in the root `terragrunt.hcl` so every child module gets a correctly-scoped backend (state path derived from the module's position in the directory tree) without hand-writing a backend block per component. Same for `generate "provider"` — one provider configuration inherited everywhere, not duplicated.

3. **Use `dependency` blocks for cross-module references**, not hardcoded values or manual apply-ordering. A `dependency` block reads another module's outputs directly (`dependency.vpc.outputs.vpc_id`), which both wires the value correctly and gives Terragrunt the information to order `run-all` operations correctly. Hardcoding a value that should come from another module's output is the most common way environments drift out of sync.

4. **Design `run-all` order deliberately.** `terragrunt run-all apply` orders execution based on the dependency graph built from `dependency` blocks — if two modules should apply in a specific order but have no data dependency between them, add a `dependencies` block (the plural, ordering-only form) to make that explicit rather than relying on luck or alphabetical directory ordering.

5. **Keep environment-specific values in `inputs`, not duplicated `.tf` logic.** The actual resource/module logic should live once (either in a shared Terraform module referenced via `terraform { source = ... }`, or the standard module structure from terraform-authoring); Terragrunt's job is supplying per-environment `inputs` and wiring dependencies, not re-implementing logic per environment.

6. **Mock outputs for planning in isolation.** When running `plan` on a module whose dependencies haven't been applied yet (common in CI for a fresh environment), use `mock_outputs` scoped to plan-only commands so the plan can proceed without a chicken-and-egg failure — but confirm mocked values are clearly fake (not plausible-looking real values) so a mistakenly-applied plan with mocks is obvious, not silently wrong.

## Reference Material
- Terragrunt documentation — `include`, `dependency`/`dependencies`, `generate`, `run-all` semantics
- terraform-authoring — for the underlying Terraform module structure Terragrunt orchestrates
- Composes with terraform-review for the review pass on the underlying HCL once the Terragrunt structure is sound

## Notes
- Copy-pasted `terragrunt.hcl` files across environments with only variable values changed is the exact anti-pattern this skill exists to catch — the fix is almost always a missing `include` from a shared root config.
- A `dependency` block without `mock_outputs` breaks any CI plan run on a fresh environment where the dependency hasn't been applied yet — add mocks scoped to `plan` commands specifically.
- Don't let Terragrunt's DRY convenience become an excuse to skip terraform-review's HCL-level checks (state safety, IAM least privilege) — orchestration being clean doesn't mean the underlying resources are safe.
