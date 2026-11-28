---
name: terraform-review
description: Review Terraform and Terragrunt code for correctness, security, state safety, and module design. Covers state management, provider version pinning, resource naming, IAM least privilege, drift risk, plan output review, and module structure. Use this whenever the user pastes Terraform HCL, asks for a plan review before apply, asks about state file safety, or wants a Terraform module reviewed before merge.
---

# Terraform Review

Use this skill to review Terraform or Terragrunt code before it gets applied, especially for changes touching IAM, networking, or state.

## When to Use
- User pastes .tf files or a terraform plan output for review
- User asks whether a Terraform change is safe to apply
- User is designing a new module and wants a structure review
- User asks about state file management, locking, or drift

## When Not to Use
- Question is about the Kubernetes objects a Terraform module creates once running, use kubernetes-troubleshooting instead
- Question is about application code security, use code-review-security-data instead
- Scaffolding a new module, choosing a test strategy, or setting up a Terraform CI/CD pipeline, use terraform-authoring instead
- The repo uses Terragrunt and the question is about DRY structure, dependency blocks, or run-all ordering rather than the underlying HCL, use terragrunt-patterns instead

## Steps

1. **State safety check.**
   - Confirm remote state backend (S3 with DynamoDB lock, or Terraform Cloud), never local state for anything shared
   - Confirm state bucket has versioning and encryption enabled
   - For Terragrunt, confirm `remote_state` block is DRY and consistent across environments

2. **Provider and version pinning.**
   - Provider versions pinned with a `~>` constraint, not left floating
   - Terraform required_version set
   - No mixing of provider versions across modules in the same run

3. **Plan output review, if provided.**
   - Read every `-/+` (replace) line carefully, that means destroy and recreate, confirm it is intended
   - Flag any unexpected deletion, especially of stateful resources like databases, volumes, or IAM roles in use
   - Confirm resource counts match expectation, a plan showing 40 changes for a one line edit is a signal something is wrong

4. **IAM least privilege.**
   - No wildcard `Action: "*"` or `Resource: "*"` unless explicitly justified
   - Scope policies to specific ARNs and actions
   - For EKS IRSA or AKS workload identity, confirm trust policy is scoped to the specific service account, not the whole cluster

5. **Networking review.**
   - Security groups and NSGs reviewed for open ingress, especially 0.0.0.0/0 on anything besides load balancers
   - Private subnets used for compute and data resources where possible
   - No hardcoded CIDR blocks that should be variables

6. **Module design.**
   - Inputs and outputs clearly typed and documented
   - No hardcoded values that should be variables (region, account id, environment name)
   - Reusable modules avoid provider blocks inside them, provider passed from the root
   - Sensitive outputs marked `sensitive = true`

7. **Naming and tagging.**
   - Consistent naming convention across resources
   - Required tags present (environment, owner, cost center, or whatever the org standard is)

8. **Secrets check.**
   - No hardcoded credentials, API keys, or passwords in .tf or .tfvars files
   - Sensitive variables sourced from a secrets manager or environment, and `.tfvars` with secrets excluded from git

## Output Format

List findings grouped by state safety, IAM, networking, and module design. For each finding give severity, exact file and resource block, and the fixed HCL snippet. Call out anything that would cause a destructive change explicitly, before anything else.

## Reference Material
- The `terraform` MCP server looks up current provider and module documentation; see `mcp/catalog/terraform.md`.
- Official docs: [Terraform Language Documentation](https://developer.hashicorp.com/terraform/language) (HashiCorp), [OpenTofu Language Documentation](https://opentofu.org/docs/language/) — authoritative for current provider/resource/state semantics, which change across major versions.
- terraform-authoring (this repo) — module scaffolding, testing, and CI/CD setup for new work, complementary to this skill's review focus.

## Notes
- Be concrete, cite exact resource blocks and file paths
- Never assume an apply is safe without seeing the plan, if no plan is provided, say so and ask for one before giving a final go or no go
- Treat any unexpected resource deletion in a plan as the highest priority finding
