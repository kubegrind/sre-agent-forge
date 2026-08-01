---
name: aws-eks-ecs-ops
description: Operate and troubleshoot the AWS-specific integration layer under EKS and ECS container workloads. For EKS this means IRSA, VPC CNI ENI exhaustion, Cluster Autoscaler/Karpenter, Fargate profiles, and ALB/NLB ingress — not generic pod scheduling/crash triage. For ECS (Fargate or EC2 launch type) it's the primary skill for task/service failures, since ECS has no Kubernetes layer underneath. Use when the failure traces to an AWS-managed component (ENI limits, IAM role for service account, load balancer target health, capacity provider) or for any ECS task/service problem.
---

# AWS EKS / ECS Operations

Use this skill for the AWS-specific layer of container operations: ECS task/service troubleshooting end to end, and the EKS integration points that sit between Kubernetes and AWS (networking, IAM, load balancing, autoscaling). For generic Kubernetes pod/scheduling/RBAC triage on EKS, use kubernetes-troubleshooting first — come here when the root cause turns out to be AWS-side.

## When to Use
- ECS task fails to start, flaps, or is stuck in PENDING/STOPPED (this is the primary skill for all ECS issues)
- EKS failure traced to VPC CNI ENI/IP exhaustion, IRSA role misconfiguration, Fargate profile selector mismatch, or Cluster Autoscaler/Karpenter scale-up denial
- ALB/NLB ingress or target group health failing for an EKS or ECS service
- Cluster or node group capacity/scaling issue
- User asks for a cluster or service health check before an on-call handoff or postmortem

## When Not to Use
- Generic EKS pod triage — CrashLoopBackOff from an app bug, Pending from resource requests, probe misconfig, RBAC denies — start with kubernetes-troubleshooting; come back here only if it points to an AWS-managed cause
- Pure Kubernetes questions unrelated to AWS specifics (generic manifest authoring), answer directly
- Infra provisioning of the cluster itself (new EKS cluster, VPC, IAM roles for the cluster), use aws-iac-cdk-cloudformation instead
- Root-cause investigation spanning CloudTrail/CloudWatch across multiple services, or a multi-system outage, use aws-incident-response (AWS-specific evidence) or incident-response (overall triage/postmortem framework) instead
- IAM policy or permission boundary review beyond a quick role-has-the-permission-it-needs check, use aws-iam-security-review instead
- Authoring/optimizing the Dockerfile or Helm chart itself rather than troubleshooting a deployed workload, use docker-development or helm-chart-builder instead
- VPC/subnet/routing/DNS design at the network layer rather than the container's networking config, use cloud-networking instead

## Steps

1. **Scope the failure.** Identify cluster/service name, region, account, and whether it's EKS or ECS, launch type (Fargate vs EC2), and blast radius (one pod/task vs whole service vs whole cluster).

2. **Pull current state.**
   - EKS: `kubectl get pods -o wide`, `kubectl describe pod <name>`, `kubectl get events --sort-by=.lastTimestamp` (use kubernetes-troubleshooting's fuller triage if the cause looks app-level rather than AWS-level).
   - ECS: `aws ecs describe-services`, `aws ecs describe-tasks`, `aws ecs describe-task-definition`, check stopped task `stoppedReason`.

3. **Classify the failure category** and drill in:
   - **Scheduling (AWS-side)** — Fargate profile selector mismatch, ECS capacity provider out of capacity, node group launch template errors.
   - **Image/pull (AWS-side)** — cross-account or wrong-region ECR permission, VPC endpoint for ECR missing in a private-subnet cluster.
   - **Networking** — security group rules between ALB/NLB and target group, VPC CNI ENI/IP exhaustion (check `AWS_VPC_ENI_LIMIT`, `aws eks describe-cluster`), target group health check path/port mismatch.
   - **Autoscaling** — Cluster Autoscaler/Karpenter logs for scale-up denial reasons, ECS Service Auto Scaling policy/alarm state.
   - **IAM boundary** — confirm the pod's IRSA role or task execution/task role has the permissions the failure implies (ECR pull, Secrets Manager, CloudWatch Logs). For a deeper policy audit, hand off to aws-iam-security-review.

4. **Propose the fix** with the smallest safe change: correct security group rule, fix Fargate profile/capacity provider config, adjust scaling policy thresholds, or roll back the last task definition revision.

5. **Verify.** Re-check pod/task status, target group health, and confirm no new alarms fired. Note the rollback command in case the fix regresses.

## Reference Material
- AWS official docs: [Amazon EKS User Guide](https://docs.aws.amazon.com/eks/latest/userguide/), [Amazon ECS Developer Guide](https://docs.aws.amazon.com/AmazonECS/latest/developerguide/), [Amazon VPC CNI plugin](https://docs.aws.amazon.com/eks/latest/userguide/pod-networking.html) — authoritative source for current IP/ENI limits, Fargate profile behavior, and capacity provider semantics, which change across AWS releases.
- AWS MCP Server / `aws-core` plugin from `aws/agent-toolkit-for-aws` covers containers, networking, and observability tooling this skill assumes is available.
- `kubectl` and `aws ecs`/`aws eks` CLI output should be treated as ground truth over assumptions.
- kubernetes-troubleshooting — use first for EKS pod-level triage that isn't obviously AWS-caused.

## Notes
- Always confirm region and account before running any state-changing command; AWS CLI defaults are easy to get wrong across multiple profiles.
- Prefer rollback over forward-fix when a recent deploy is the likely cause and the incident is user-facing.
- Never scale down or delete resources without confirming blast radius with the user first.
