---
name: aws-iac-cdk-cloudformation
description: Author, review, and debug AWS infrastructure as code written in CloudFormation or AWS CDK (TypeScript/Python). Covers stack design, drift detection, failed deployments/rollbacks, and choosing the right service (serverless vs containers vs managed DB). Use when the user is writing or fixing a CFN template, CDK stack, or asks why a stack failed to deploy or is stuck in a rollback state.
---

# AWS Infrastructure as Code (CDK / CloudFormation)

Use this skill for infrastructure-as-code work on AWS: writing new stacks, reviewing existing ones, and diagnosing deployment failures.

## When to Use
- User is writing or editing a CDK stack (TypeScript or Python) or a raw CloudFormation template
- A `cdk deploy` or CloudFormation stack update failed, is stuck in `UPDATE_ROLLBACK_FAILED`, or shows drift
- User needs help choosing between serverless (Lambda/API Gateway/Step Functions), containers (EKS/ECS/Fargate), or managed services (RDS/DynamoDB) for a new component
- User wants a review of an existing stack for cost, security group hygiene, or over-permissioned IAM before merging

## When Not to Use
- Runtime troubleshooting of already-deployed container workloads, use aws-eks-ecs-ops instead
- Pure IAM least-privilege audit, use aws-iam-security-review instead
- The repo already uses Terraform/OpenTofu, or the user is choosing between Terraform and CDK/CloudFormation for a new project — use terraform-authoring for scaffolding or terraform-review for review; don't suggest switching IaC tools mid-project without being asked

## Steps

1. **Establish current state.** Run `cdk diff` or `aws cloudformation describe-stack-events --stack-name <name>` to see what's already deployed vs what's proposed. For failures, pull the last few `describe-stack-events` entries — the first `ROLLBACK_IN_PROGRESS` or `CREATE_FAILED`/`UPDATE_FAILED` event has the real reason, later events are cascading cleanup noise.

2. **For new infrastructure**, pick the simplest service that meets the requirement:
   - Event-driven, bursty, or low-baseline-traffic workloads → Lambda + API Gateway/EventBridge/SQS.
   - Long-running services with custom runtimes or existing container images → ECS Fargate (default) or EKS (only if the team already runs Kubernetes elsewhere or needs its ecosystem).
   - Relational data with existing SQL tooling → RDS/Aurora; high-scale key-value or single-digit-ms access patterns → DynamoDB.
   - Default to managed/serverless over self-hosted unless there's a stated reason (existing expertise, portability requirement, cost at scale).

3. **Write or edit the stack** following existing repo conventions (naming, tagging, construct organization). Keep stacks environment-parameterized rather than hardcoding account IDs or ARNs. Use L2/L3 CDK constructs over raw `CfnResource` where available.

4. **Check for common failure causes** before deploying:
   - IAM role/policy referencing a resource that doesn't exist yet (circular dependency) — reorder or use `Fn::GetAtt`/CDK cross-stack refs correctly.
   - Resource naming collisions (S3 bucket names are global, some resources don't allow re-creation with the same name).
   - Missing `DeletionPolicy`/`removalPolicy` on stateful resources (RDS, S3 with data) before a destructive update.
   - Security group or subnet references crossing VPCs that aren't peered.

5. **For a stuck rollback**, do not force-delete without confirming with the user — check if `continue-update-rollback` with `--resources-to-skip` is viable first, since it avoids losing resources that deployed fine.

6. **Review pass** (if reviewing, not authoring): flag `*` in IAM policies, security groups open to `0.0.0.0/0` on non-web ports, missing encryption-at-rest, and stacks without deletion protection on production databases.

## Reference Material
- AWS official docs: [AWS CDK Developer Guide](https://docs.aws.amazon.com/cdk/v2/guide/home.html), [AWS CloudFormation User Guide](https://docs.aws.amazon.com/AWSCloudFormation/latest/UserGuide/Welcome.html) — authoritative for current construct/resource property shapes, which the CDK/CFN APIs change across versions.
- `aws-core` plugin from `aws/agent-toolkit-for-aws` bundles CDK/CloudFormation guidance and the AWS MCP Server for live API/documentation lookups — prefer it over guessing current AWS API shapes.
- Treat `cdk diff` / `describe-stack-events` output as ground truth over prior assumptions about stack state.

## Notes
- Never run `cdk deploy`, stack deletes, or `continue-update-rollback` against a production stack without explicit user confirmation — these are hard to reverse.
- Stateful resources (databases, S3 buckets with data) need `RETAIN` deletion policy by default; only use `DESTROY` in dev/test environments.
- If the user hasn't stated the target environment, ask — deploying to the wrong account/region is a common costly mistake.
