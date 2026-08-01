---
name: cloud-cost-optimization
description: Reduce cloud infrastructure cost without harming reliability — rightsizing, reserved/spot capacity strategy, storage tiering, idle resource cleanup, and multi-cloud/DR cost tradeoffs. Use when cloud spend is rising unexpectedly, the user wants a cost audit, is choosing between commitment models (on-demand/reserved/spot), or is evaluating a disaster-recovery architecture's cost tradeoff.
---

# Cloud Cost Optimization

Use this skill for infrastructure spend specifically — compute/storage/network cost architecture — as opposed to LLM API cost (llm-cost-optimizer) or the service-selection decision itself when first building something (aws-iac-cdk-cloudformation/terraform-authoring cover "which service," this skill covers "how to run it cheaply once chosen").

## When to Use
- Cloud spend is rising and needs investigation
- User wants a cost audit of existing infrastructure
- Choosing between on-demand, reserved/savings-plan, and spot capacity
- Evaluating the cost tradeoff of a disaster-recovery or multi-region architecture
- Storage costs need review (tiering, lifecycle policies, snapshot sprawl)

## When Not to Use
- LLM/AI API spend specifically, use llm-cost-optimizer instead
- Initial service selection for new infrastructure (which compute/database service to use), use aws-iac-cdk-cloudformation or terraform-authoring instead — this skill optimizes cost on infrastructure already chosen and running
- GitHub Actions CI minutes/billing, use github-actions-efficiency instead

## Steps

1. **Find the actual spend concentration before optimizing anything.** Cost is almost never evenly distributed — pull a cost breakdown by service, then by resource, and identify the top 3-5 line items driving the bill. Optimizing a resource that's 2% of spend while ignoring the one that's 40% is wasted effort, however satisfying the small fix feels.

2. **Rightsize before committing to capacity discounts.** Check actual utilization (CPU/memory/IOPS) against provisioned capacity for the top spend items — an oversized instance on a 3-year reserved commitment locks in waste for 3 years. Rightsize first, then decide commitment strategy on the corrected baseline.

3. **Match commitment model to workload predictability**:
   - **On-demand** — unpredictable or short-lived workloads, or anything still being rightsized/validated.
   - **Reserved instances / savings plans** — steady-state baseline load that's been stable for a meaningful observation window (weeks, not days) — commit to the floor of observed usage, not the peak.
   - **Spot/preemptible** — fault-tolerant, interruptible workloads (batch processing, CI runners, stateless workers with graceful handling of termination) — never for stateful or availability-critical workloads without an explicit interruption-handling design.

4. **Audit for idle and orphaned resources** — the highest-signal quick wins: unattached storage volumes, unused Elastic IPs, idle load balancers with no healthy targets, snapshots with no retention policy accumulating indefinitely, non-production environments left running outside business hours, old AMIs/images never cleaned up. These typically cost real money for zero value and have no reliability tradeoff to weigh.

5. **Tier storage by access pattern**, not by default. Data accessed frequently stays on standard/hot storage; infrequently accessed data moves to a cooler tier (S3 Infrequent Access/Glacier or equivalent) via lifecycle policy rather than manual intervention. Confirm retrieval cost and latency of a cooler tier are acceptable for the actual access pattern before moving anything — cold storage optimizes cost only if the "infrequent access" assumption holds.

6. **Weigh DR/multi-region cost against the actual RTO/RPO requirement**, not against "more redundancy is always better." Full active-active multi-region duplicates cost roughly linearly with region count; a warm-standby or backup-and-restore DR pattern costs far less but has a longer recovery time. Get the required RTO/RPO from the business first, then pick the cheapest architecture that meets it — don't default to the most redundant option without that number.

7. **Set spend alerting and budgets** as an ongoing control, not a one-time audit — a budget alert at 80%/100%/120% of expected spend catches the next cost regression before it becomes a quarter-end surprise.

## Reference Material
- Cloud provider cost explorer / cost management tooling for the spend-concentration pass
- Composes with aws-observability-monitoring (cost anomaly alerting alongside operational alarms) and slo-architect (RTO/RPO framing overlaps with reliability targets)

## Notes
- Never recommend spot/preemptible capacity for a workload without confirming it can tolerate interruption — this is a reliability tradeoff dressed as a cost optimization, and getting it wrong causes outages, not just savings.
- A reserved-capacity commitment made before rightsizing is a common self-inflicted waste — always rightsize first.
- "Turn it off outside business hours" is the highest-leverage, lowest-risk savings for non-production environments and is frequently left undone simply because nobody automated it — check for this before more complex optimizations.
