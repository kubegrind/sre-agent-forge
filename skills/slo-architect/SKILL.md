---
name: slo-architect
description: Define, review, and operate SLOs, SLIs, and error budgets — target setting, multi-window burn-rate alerting, and catching common SLO design bugs (target too aggressive, window too short, conflicting SLOs, missing SLI definition). Use when the user wants to set a reliability target, define an SLO, calculate an error budget, design burn-rate alerts, or review an existing SLO for soundness. Not a generic observability skill — specifically the SLO discipline.
---

# SLO / SLI / Error Budget Design

Use this skill for the SLO discipline specifically: picking the right SLI, setting a defensible target, and alerting on budget burn — not general dashboarding (aws-observability-monitoring covers that).

## When to Use
- Defining a new SLO for a service ("what should our SLO be")
- Calculating or reviewing an error budget and how fast it's burning
- Designing multi-window burn-rate alerts
- Reviewing an existing SLO that feels wrong (too many pages, too few, or nobody trusts it)

## When Not to Use
- General dashboard/alarm setup unrelated to a formal SLO, use aws-observability-monitoring instead
- The SLO is fine and the question is why a specific alarm fired, use aws-incident-response or incident-response
- Progressive delivery mechanics that reference an SLO as a gate (canary analysis), use argo-rollout-strategy — this skill defines the target, that skill consumes it

## Steps

1. **Pick the SLI first, not the target.** An SLI must be a ratio of good events to valid events, measured from the user's perspective (request success rate, latency under threshold, freshness) — not a raw metric like CPU or queue depth. If the team can't state the SLI as "the proportion of X that met Y," the SLO isn't ready to define yet.

2. **Set the target from user tolerance, not aspiration.** Ask: what failure rate would users actually notice and complain about? A target tighter than that (e.g. 99.99% when users tolerate 99.9%) burns engineering effort on invisible reliability. A target looser than user tolerance means the SLO won't catch real degradation before users do.

3. **Check for common SLO bugs** when reviewing an existing one:
   - **Target too aggressive** relative to the dependency chain — a service can't have a tighter SLO than the sum of its critical dependencies' unreliability allows, without an unrealistic error budget.
   - **Window too short** — a 1-hour window makes the SLO noisy and prone to false alarms from brief blips; 28-30 day rolling windows are standard for the target itself (shorter windows are for burn-rate alerting, not the SLO target).
   - **Conflicting SLOs** — two SLOs on the same service that can't both be met simultaneously (e.g. 99.99% availability and 99.99% of requests under 100ms when p99.99 latency naturally exceeds that under normal load).
   - **No SLI definition**, just a target number with no agreed measurement — makes the SLO unenforceable and disputed during incidents.

4. **Calculate the error budget.** Budget = (1 - SLO target) × total valid events in the window. State it in both percentage and absolute terms (e.g. "99.9% over 30 days = 43.2 minutes of budget") — absolute terms make burn rate intuitive to engineers mid-incident.

5. **Design multi-window burn-rate alerts**, not a single threshold on the SLI itself:
   - **Fast burn** (short window, e.g. 1h, high burn-rate multiplier like 14.4x) — catches a severe ongoing incident, pages immediately.
   - **Slow burn** (long window, e.g. 6h or 3d, lower multiplier like 6x or 1x) — catches a persistent but less acute degradation, tickets rather than pages.
   - Require both windows to trip together for the fast-burn page (reduces false positives from brief spikes) — this is the standard Google SRE workbook pattern.

6. **State the budget policy explicitly.** What happens when the budget is exhausted — feature freeze, mandatory reliability work, escalation to leadership? An SLO without a consequence for burning through the budget is a dashboard, not a contract.

## Scripts
- `scripts/error_budget_calculator.py` (stdlib only) — computes the error budget in absolute time/event terms for a given target and window, and derives fast-burn/slow-burn alert thresholds from stated budget-consumption percentages. Use this instead of hand-deriving the burn-rate math each time: `python scripts/error_budget_calculator.py --target 99.9 --window-days 30 --requests-per-day 1000000`

## Reference Material
- Google SRE Workbook — SLO chapter, multi-window burn-rate alerting design
- aws-observability-monitoring — for the underlying metric/alarm infrastructure once the SLO and burn-rate thresholds are defined
- Composes with argo-rollout-strategy (SLO as a canary-analysis gate) and incident-response (budget burn as an escalation trigger)

## Notes
- "NOT a generic observability skill" — resist scope creep into general dashboard/alarm work; that's aws-observability-monitoring's job. This skill is specifically about the target-setting and burn-rate discipline.
- A team's first SLO is almost always too tight. Start looser than feels comfortable and tighten once real budget-burn data exists.
- Don't let an SLO get set by fiat from a single stakeholder — it needs to reflect both user tolerance (bottom-up data) and business risk tolerance (top-down), or it won't survive its first real incident dispute.
