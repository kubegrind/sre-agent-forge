---
name: cloud-networking
description: Design and troubleshoot cloud and hybrid network infrastructure — VPC/subnet design, routing, DNS, peering/transit gateways, and network security (security groups, NACLs, network policies). Use when designing a new VPC/network topology, troubleshooting connectivity between services, reviewing network security posture, or connecting cloud to on-prem/hybrid infrastructure.
---

# Cloud Networking

Use this skill for network topology design and connectivity troubleshooting at the VPC/routing/DNS layer, as opposed to the application-layer networking already covered inside aws-eks-ecs-ops (container-to-load-balancer specifics) or kubernetes-troubleshooting (in-cluster service/DNS issues).

## When to Use
- Designing a new VPC/subnet layout (public/private subnet split, CIDR planning, multi-AZ)
- Connectivity broken between services/VPCs/on-prem and the cause isn't at the container/pod layer
- Reviewing network security posture (security groups, NACLs, exposed ingress)
- Setting up VPC peering, transit gateway, or hybrid (VPN/Direct Connect) connectivity
- DNS design or troubleshooting at the infrastructure level (Route 53/private hosted zones, resolution across VPCs)

## When Not to Use
- Connectivity issue is between a container/pod and its target group or between pods in a cluster, use aws-eks-ecs-ops or kubernetes-troubleshooting instead — those own the workload-layer networking
- The question is about IAM/resource-level access control rather than network reachability, use aws-iam-security-review instead
- Provisioning the network as code (writing the actual Terraform/CDK), use terraform-authoring or aws-iac-cdk-cloudformation for the IaC itself — this skill covers the design and troubleshooting

## Steps

1. **CIDR planning before anything else.** Plan address space with room to grow — undersized VPC/subnet CIDRs are expensive to fix later (often requiring a new VPC and migration). Reserve non-overlapping ranges across VPCs/accounts/regions from the start if peering or transit connectivity is ever likely, even if not needed immediately — overlapping CIDRs block peering entirely and force a redesign.

2. **Subnet design by exposure, not by convenience.** Public subnets only for resources that genuinely need direct internet ingress (load balancers, NAT gateways, bastion hosts) — everything else (compute, databases) in private subnets reachable only through the load balancer/NAT path. Spread subnets across multiple AZs for anything requiring high availability; a single-AZ subnet is a single point of failure regardless of how redundant the compute layer looks.

3. **Trace connectivity failures layer by layer**, not by guessing:
   - Route tables — does a route exist from source to destination subnet/CIDR?
   - Security groups — stateful, check both the source's outbound rule and destination's inbound rule.
   - NACLs — stateless, check both inbound and outbound explicitly since return traffic needs its own allow rule.
   - DNS resolution — is the name resolving to the expected address at all before assuming a routing/security problem?
   - Peering/transit gateway route propagation — a peering connection existing doesn't mean routes are propagated on both sides.

4. **Security group and NACL review**: no ingress from `0.0.0.0/0` on anything but public-facing load balancer ports (80/443), source security groups referenced by ID rather than CIDR where the source is another AWS resource (tracks with the resource, not a potentially-reused IP), and NACLs used sparingly as a coarse second layer — security groups should carry the primary access-control logic since NACL rule-ordering mistakes are a common source of silent, hard-to-debug drops.

5. **DNS design**: private hosted zones for internal service discovery rather than hardcoded IPs, split-horizon DNS if the same domain needs different resolution internally vs externally, and explicit DNS resolution across VPC peering/transit gateway connections (peering alone doesn't propagate private DNS resolution without an explicit setting).

6. **Hybrid connectivity (VPN/Direct Connect)**: confirm redundancy (a single VPN tunnel or Direct Connect circuit is a single point of failure for hybrid connectivity), BGP route propagation is correct in both directions, and that on-prem and cloud-side CIDR ranges don't overlap.

## Reference Material
- AWS VPC design documentation — subnet/route table/NACL/security-group interaction model
- Composes with aws-eks-ecs-ops (workload-layer networking once traffic reaches a container), aws-iam-security-review (access control vs network reachability are different layers, review both)

## Notes
- Security groups are stateful (return traffic auto-allowed), NACLs are stateless (return traffic needs its own explicit rule) — this distinction is the single most common source of "it should work" NACL debugging confusion.
- Overlapping CIDR ranges between VPCs is the most expensive network design mistake to fix after the fact — check this before any VPC is provisioned, not after peering is needed.
- Referencing a security group by CIDR for a source that's actually another AWS resource is fragile — prefer security-group-to-security-group references so the rule tracks the resource even if its IP changes.
