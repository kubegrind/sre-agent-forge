---
name: slo-architect
description: Define, review, and operate SLOs, SLIs, and error budgets — target setting, multi-window burn-rate alerting, and catching common SLO design bugs (target too aggressive, window too short, conflicting SLOs, missing SLI definition). Use when the user wants to set a reliability target, define an SLO, calculate an error budget, design burn-rate alerts, or review an existing SLO for soundness. Not a generic observability skill — specifically the SLO discipline.
---

# SLO / SLI / Error Budget Design

Choose an SLI, set a defensible target, and alert on budget burn.

## When to Use
- Defining a new SLO for a service ("what should our SLO be")
- Calculating or reviewing an error budget and how fast it's burning
- Designing multi-window burn-rate alerts
- Reviewing an existing SLO that feels wrong (too many pages, too few, or nobody trusts it)

## When Not to Use
- General dashboard/alarm setup unrelated to a formal SLO, use aws-observability-monitoring instead
- The SLO is fine and the question is why a specific alarm fired, use alert-investigation, aws-incident-response or incident-response
- Progressive delivery mechanics that reference an SLO as a gate (canary analysis), use argo-rollout-strategy — this skill defines the target, that skill consumes it

## Steps

1. **Pick the SLI before the target.** It is a ratio of good events to valid events seen by the user (success rate, latency under a threshold, freshness), not CPU or queue depth. If the team cannot state it as "the proportion of X that met Y", the SLO is not ready.

2. **Set the target from user tolerance.** Ask what failure rate users would notice. A tighter target spends effort nobody sees; a looser one misses real degradation.

3. **Check an existing SLO for common bugs:**
   - **Too aggressive** for its dependencies: a service cannot beat the combined unreliability of its critical dependencies.
   - **Window too short**: use 28 to 30 rolling days for the target. Short windows are for burn-rate alerts.
   - **Conflicting SLOs** that cannot both be met.
   - **No SLI definition**, only a number.

4. **Calculate the error budget**: (1 - target) x valid events in the window. State it as a percentage and in absolute terms (99.9% over 30 days = 43.2 minutes).

5. **Alert on burn rate, with several windows:**
   - **Fast burn** (for example 1h at 14.4x): page.
   - **Slow burn** (for example 6h at 6x, 3d at 1x): 6h pages or tickets by team policy, 3d tickets.
   - Require a short confirmation window (for example 5m with the 1h) to trip too, so brief spikes do not page.

6. **State the budget policy.** Say what happens when it is exhausted: feature freeze, reliability work or escalation.

## Scripts
- `scripts/error_budget_calculator.py` — computes the error budget in absolute time/event terms for a given target and window, and derives fast-burn/slow-burn alert thresholds from stated budget-consumption percentages. Use this instead of hand-deriving the burn-rate math each time: `python scripts/error_budget_calculator.py --target 99.9 --window-days 30 --requests-per-day 1000000`

## Reference Material
- Google SRE Workbook — SLO chapter, multi-window burn-rate alerting design
- aws-observability-monitoring — for the underlying metric/alarm infrastructure once the SLO and burn-rate thresholds are defined
- Composes with argo-rollout-strategy (SLO as a canary-analysis gate) and incident-response (budget burn as an escalation trigger)

## Notes
- A team's first SLO is almost always too tight. Start looser than feels comfortable and tighten once real budget-burn data exists.
- Don't let an SLO get set by fiat from a single stakeholder — it needs to reflect both user tolerance (bottom-up data) and business risk tolerance (top-down), or it won't survive its first real incident dispute.
