---
name: kubernetes-troubleshooting
description: Diagnose and fix Kubernetes cluster and workload problems, covering pod crash loops, scheduling failures, networking issues, resource pressure, and RBAC problems on EKS, AKS, or any Kubernetes cluster. Use this whenever the user pastes kubectl output, describes pods stuck pending or crashing, mentions image pull errors, OOMKilled, CrashLoopBackOff, node pressure, or asks why a deployment is not working.
---

# Kubernetes Troubleshooting

Work through a Kubernetes problem in a fixed order.

## When to Use
- Pod is CrashLoopBackOff, Pending, ImagePullBackOff, or OOMKilled
- Service is not routing traffic, or a deployment rollout is stuck
- Node pressure, eviction, or scheduling failures
- RBAC denies, service account or workload identity permission errors
- User pastes kubectl output and asks what is wrong

## When Not to Use
- Question is about ArgoCD sync state or GitOps rollout strategy, use argo-rollout-strategy instead
- Question is about Terraform provisioning of the cluster itself, use terraform-review instead
- On EKS, once triage points to an AWS-managed cause (VPC CNI ENI exhaustion, IRSA role, Fargate profile, Cluster Autoscaler/Karpenter, ALB/NLB target health), switch to aws-eks-ecs-ops for the AWS-specific fix
- Whole-cluster or multi-service outage needing a formal incident timeline/postmortem, use incident-response alongside this skill
- Building a Kubernetes Operator/CRD/reconcile loop, use kubernetes-operator instead; authoring or optimizing the Helm chart itself, use helm-chart-builder instead — this skill is for troubleshooting already-running workloads
- Resource usage over time from Prometheus, use kubernetes-metrics alongside this skill
- GPUs, device plugins, DCGM or CUDA, use gpu-kubernetes-troubleshooting instead; the node's operating system, use linux-troubleshooting instead
- The cluster is AKS and the cause is on the Azure side, use Microsoft's aks-troubleshooting (see docs/azure.md); Azure authorization failures, use azure-rbac-review
- `ImagePullBackOff` caused by the registry itself (auth, tag, platform, rate limit), use docker-registry-operations alongside this skill; containers on a plain Docker host, use docker-runtime-troubleshooting instead

## Steps

1. **Establish the blast radius.** One pod, one deployment, one namespace, or cluster wide. Ask for `kubectl get pods -n <namespace>` output if not given.

2. **Pod level triage.**
   - `kubectl describe pod <pod>` for events, look at the Events section first, it usually names the exact problem
   - CrashLoopBackOff: check `kubectl logs <pod> --previous` for the actual crash reason, not just current logs
   - Pending: check node resource availability, taints and tolerations, node selectors, PVC binding
   - ImagePullBackOff: check image name and tag, registry auth, imagePullSecrets
   - OOMKilled: compare resource limits against actual memory usage, check for a memory leak vs an undersized limit

3. **Networking triage.**
   - Confirm service selector matches pod labels exactly
   - Confirm endpoints are populated, `kubectl get endpointslices -l kubernetes.io/service-name=<service>`
   - Check NetworkPolicy objects for unintended denies
   - For DNS issues, check CoreDNS pod health and logs

4. **Node and resource pressure.**
   - `kubectl top nodes` and `kubectl describe node` for pressure conditions
   - Check for eviction events and their reason (DiskPressure, MemoryPressure)
   - Check cluster autoscaler logs if nodes are not scaling as expected

5. **RBAC and identity.**
   - Reproduce with `kubectl auth can-i <verb> <resource> --as=<subject>`
   - For EKS, check IAM role trust policy and service account annotation for IRSA
   - For AKS, check workload identity federation and the federated credential subject match

6. **Rollout specific issues.**
   - `kubectl rollout status deployment/<name>` and `kubectl rollout history`
   - Check readiness and liveness probe configuration, a bad probe is the most common stuck-rollout cause

## MCP Tools

When the `kubernetes-mcp` server is configured, prefer its read-only tools for evidence. The steps above still decide what to look at.

| Step | Tool |
|---|---|
| Blast radius | `list_namespaces`, `list_pods` |
| Pod-level triage | `describe_pod`, `get_pod_events`, `get_pod_logs` (`previous=true` for crash loops) |
| Networking | `get_service_endpoints` |
| Node and resource pressure | `get_node_health`, `get_resource_usage` |
| Rollouts | `get_deployment_status`, `get_rollout_status` |

`log_deleted: true` from `get_pod_logs`, or `unable to retrieve container logs` from `kubectl`, means the kubelet already deleted that container. It is not application output.

NetworkPolicy, RBAC (`kubectl auth can-i`), PVC and CoreDNS checks have no tool; use read-only `kubectl`. Setup: `mcp/custom/kubernetes-mcp/README.md`.

## Output Format

State the root cause plainly first, then the fix. Give the exact kubectl command or manifest change needed. If multiple causes are possible, list them ranked by likelihood with the command that would confirm or rule out each one.

## Reference Material
- Kubernetes official docs: [Debug Running Pods](https://kubernetes.io/docs/tasks/debug/debug-application/debug-running-pod/), [Debug Services](https://kubernetes.io/docs/tasks/debug/debug-application/debug-service/), [Troubleshoot Clusters](https://kubernetes.io/docs/tasks/debug/debug-cluster/) — authoritative for current `kubectl` diagnostic commands and object semantics, which evolve across Kubernetes versions.

## Notes
- Always ask for `describe` and `logs --previous` output before guessing, most crash loops are self-explanatory once you see the actual error
- Do not recommend deleting and recreating resources as a first step, find the root cause first
- Flag any hardcoded secrets or overly broad RBAC (cluster-admin bindings) spotted along the way
