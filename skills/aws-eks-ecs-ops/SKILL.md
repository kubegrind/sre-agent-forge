---
name: aws-eks-ecs-ops
description: Operate, troubleshoot, and tune container workloads running on Amazon EKS or ECS. Covers cluster and node health, pod/task scheduling failures, networking (VPC CNI, security groups, ALB/NLB ingress), autoscaling (Cluster Autoscaler, Karpenter, Service Auto Scaling), and rollout/deployment issues. Use whenever the user is debugging a crashing pod, stuck deployment, ECS task that won't start, cluster scaling problem, or asks for an EKS/ECS health check, even if they don't say "AWS" explicitly.
---

# AWS EKS / ECS Operations

Use this skill for day to day operation and troubleshooting of container workloads on AWS, on either EKS (Kubernetes) or ECS (Fargate or EC2 launch type).

## When to Use
- Pod is CrashLoopBackOff, Pending, ImagePullBackOff, or stuck Terminating on EKS
- ECS task fails to start, flaps, or is stuck in PENDING/STOPPED
- Deployment or rollout is stuck, or a canary/blue-green release is failing health checks
- Cluster, node group, or Fargate profile capacity or scaling issue
- Networking failure between services (security groups, VPC CNI ENI exhaustion, service mesh, ALB/NLB target health)
- User asks for a cluster or service health check before an on-call handoff or postmortem

## When Not to Use
- Pure Kubernetes questions unrelated to AWS specifics (generic manifest authoring), answer directly
- Infra provisioning of the cluster itself (new EKS cluster, VPC, IAM roles for the cluster), use aws-iac-cdk-cloudformation instead
- Root-cause investigation spanning CloudTrail/CloudWatch across multiple services, use aws-incident-response instead
- IAM policy or permission boundary review, use aws-iam-security-review instead

## Steps

1. **Scope the failure.** Identify cluster/service name, region, account, and whether it's EKS or ECS, launch type (Fargate vs EC2), and blast radius (one pod/task vs whole service vs whole cluster).

2. **Pull current state.**
   - EKS: `kubectl get pods -o wide`, `kubectl describe pod <name>`, `kubectl get events --sort-by=.lastTimestamp`, `kubectl top pods/nodes` if metrics-server present.
   - ECS: `aws ecs describe-services`, `aws ecs describe-tasks`, `aws ecs describe-task-definition`, check stopped task `stoppedReason`.

3. **Classify the failure category** and drill in:
   - **Scheduling** — insufficient CPU/memory on nodes, taints/tolerations mismatch, Fargate profile selector mismatch, ECS capacity provider out of capacity.
   - **Image/pull** — wrong ECR URI, missing `imagePullSecrets`/ECR auth, wrong tag, cross-account ECR permission.
   - **Startup/crash** — check container logs (`kubectl logs`, CloudWatch Logs for ECS), exit code, readiness/liveness probe misconfiguration, missing env vars/secrets.
   - **Networking** — security group rules between ALB/NLB and target group, VPC CNI ENI/IP exhaustion (`aws eks describe-cluster`, check `AWS_VPC_ENI_LIMIT`), target group health check path/port mismatch, service mesh sidecar not ready.
   - **Autoscaling** — Cluster Autoscaler/Karpenter logs for scale-up denial reasons, node group launch template errors, ECS Service Auto Scaling policy/alarm state.

4. **Check IAM boundary quickly** (without doing a full policy review): confirm the pod's IRSA role or task execution role has the permissions the failure implies (ECR pull, Secrets Manager, CloudWatch Logs). If a deeper IAM audit is needed, hand off to aws-iam-security-review.

5. **Propose the fix** with the smallest safe change: patch resource requests/limits, fix probe timing, correct security group rule, adjust scaling policy thresholds, or roll back the last deployment/task definition revision.

6. **Verify.** Re-check pod/task status, target group health, and confirm no new alarms fired. Note the rollback command in case the fix regresses.

## Reference Material
- AWS MCP Server / `aws-core` plugin from `aws/agent-toolkit-for-aws` covers containers, networking, and observability tooling this skill assumes is available.
- `kubectl` and `aws ecs`/`aws eks` CLI output should be treated as ground truth over assumptions.

## Notes
- Always confirm region and account before running any state-changing command; AWS CLI defaults are easy to get wrong across multiple profiles.
- Prefer rollback over forward-fix when a recent deploy is the likely cause and the incident is user-facing.
- Never scale down or delete resources without confirming blast radius with the user first.
