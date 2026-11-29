---
name: aws-iam-security-review
description: Review and harden AWS IAM policies, roles, and permission boundaries, and run security guardrail checks (public exposure, encryption, overly-permissive access) across an AWS account. Use when the user asks for a least-privilege review, is writing a new IAM policy/role, wants a pre-deploy security check, or asks whether something is safe to expose.
---

# AWS IAM & Security Review

IAM policy authoring and review, plus account-level guardrail checks.

## When to Use
- User is writing a new IAM policy, role, or permission boundary and wants it right the first time
- User asks for a least-privilege audit of an existing role or policy
- Pre-deploy security check: is this security group, S3 bucket, or resource policy safe to ship
- User asks whether a resource is publicly exposed or encrypted at rest/in transit

## When Not to Use
- Runtime failure that looks like a permissions error but isn't a full audit request (e.g. a pod's IRSA role is missing one permission), fix inline in aws-eks-ecs-ops instead and only escalate here for a broader review
- Active incident investigation involving a suspected compromise, start in aws-incident-response for triage, use this skill for the permissions-specific deep dive
- Network reachability/security group/NACL review rather than identity and permissions, use cloud-networking instead — the two are different layers, review both on a full security pass
- Azure role assignments and identities, use azure-rbac-review

## Steps

1. **For a new policy**, start from the specific actions and resources needed, not from managed policies with broad access. Scope `Resource` to exact ARNs where the service supports it, and add `Condition` blocks (`aws:SourceArn`, `aws:SourceAccount`, IP/VPC conditions) wherever cross-account or public-facing access is involved.

2. **For a policy/role review**, check for these red flags in order of severity:
   - `"Action": "*"` or `"Resource": "*"` combined with an `Allow` effect and no condition
   - Wildcard `iam:PassRole` (lets a principal pass any role, common privilege-escalation path)
   - Trust policies with `"Principal": "*"` or overly broad `AssumeRole` conditions
   - Long-lived access keys on IAM users instead of roles with temporary credentials
   - Policies attached directly to users instead of via groups/roles
   - Unused permissions — cross-reference with IAM Access Analyzer / Access Advisor "last accessed" data if available

3. **For account/resource-level guardrails**, check:
   - S3 buckets: block public access settings, default encryption, versioning on anything holding state
   - Security groups: no ingress from `0.0.0.0/0` on non-HTTP(S) ports, especially SSH/RDP/DB ports
   - Secrets: nothing hardcoded in code/templates — should be in Secrets Manager/Parameter Store with rotation where applicable
   - Encryption: EBS/RDS/S3 encryption at rest enabled by default; TLS enforced in transit

4. **Prioritize findings** by exploitability and blast radius, not just count — a single wildcard `AssumeRole` trust policy on a privileged role outranks ten minor unused-permission findings.

5. **Propose the minimal fix**: scoped policy diff or specific setting change, not a rewrite, unless the existing policy is unsalvageable.

## Reference Material
- AWS official docs: [IAM User Guide](https://docs.aws.amazon.com/IAM/latest/UserGuide/), [IAM Access Analyzer](https://docs.aws.amazon.com/IAM/latest/UserGuide/what-is-access-analyzer.html), [Amazon S3 block public access](https://docs.aws.amazon.com/AmazonS3/latest/userguide/access-control-block-public-access.html) — authoritative for current policy evaluation logic and condition key behavior.
- `aws-agents-for-devsecops` plugin from `aws/agent-toolkit-for-aws` bundles security scanning skills and MCP-backed IAM/Config access — prefer it for live policy simulation (`iam:SimulatePrincipalPolicy`) over manual reasoning when available.
- AWS IAM Access Analyzer findings, when available, are ground truth over manual policy reading for unused-permission claims.

## Notes
- Never apply a policy change to a production role without the user confirming — permission changes can lock out access or silently over-grant it.
- State the specific exploit scenario for each finding (who could do what) rather than a generic "this is too permissive" — makes prioritization concrete.
- Least privilege is a direction, not a one-time state — note when a finding is a quick fix vs needs an access-review process to resolve properly.
