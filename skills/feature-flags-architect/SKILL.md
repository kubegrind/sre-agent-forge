---
name: feature-flags-architect
description: Add, retire, and audit feature flags — rollout planning, kill-switch design, and flag debt/staleness cleanup. Covers flag taxonomy (release, ops, experiment, permission) and provider trade-offs (LaunchDarkly, GrowthBook, Statsig, Unleash, Flipt). Use when the user wants to ship something behind a flag, design a rollout plan, add a kill switch, or clean up stale flags.
---

# Feature Flags Architect

Flag-based rollout and flag lifecycle management.

## When to Use
- Adding a new feature flag for a rollout
- Designing a rollout plan (percentage ramp, targeting rules, kill switch)
- Auditing existing flags for staleness/debt
- Choosing a flag provider or evaluating trade-offs between them
- Removing a flag after full rollout (flag cleanup)

## When Not to Use
- Progressive delivery via traffic-shifting/canary analysis at the deployment layer (Argo Rollouts, blue-green), use argo-rollout-strategy instead — the two compose (a flag can gate a canary's exposed feature) but are different mechanisms
- The flag change is part of a chaos experiment's abort mechanism specifically, cross-reference chaos-engineering for the experiment design, this skill for the flag/kill-switch itself

## Steps

1. **Classify the flag first.** Its type sets its lifetime:
   - **Release**: gates a rollout. Remove within days to weeks of full rollout.
   - **Ops**: kill switch. Long-lived by design.
   - **Experiment**: A/B test. Remove when it concludes, win or lose.
   - **Permission**: entitlement or plan tier. Long-lived product configuration.

2. **Plan the rollout before merging.** Starting cohort, ramp schedule, metric gate per step, who can pause or abort, and the rollback path. Check whether turning the flag off is enough or state also needs cleanup.

3. **Add kill switches for risky operations**: new external dependencies, expensive work. If the flag system is unreachable, default to the safe state.

4. **Audit flag debt regularly:**
   - Release and experiment flags past their end
   - Flags with no recent evaluations
   - Targeting rules that conflict or can never match
   - Flags nobody can explain

5. **Choose a provider by requirement:**
   - **LaunchDarkly**: mature, strong targeting and experimentation, higher cost.
   - **GrowthBook**: open source, strong statistics, self-hostable.
   - **Statsig**: flags tied closely to product analytics.
   - **Unleash**: open source, self-hosted, ops and release flags.
   - **Flipt**: lightweight, self-hosted, simple rollouts.

6. **Remove flags fully.** Collapse the code to the winning path, delete the definition in the provider, and confirm no references remain.

## Scripts
- `scripts/flag_debt_scanner.py` — classifies exported flag records as OK or DEBT using type-specific staleness rules (release flags past a rollout grace period, concluded experiments, and flags at least 30 days old with zero evaluations; ops and permission flags are exempt). Takes a JSON export from whatever provider is in use — see the script's docstring for the expected record shape. Example: `python scripts/flag_debt_scanner.py flags.json --as-of 2026-08-01`

## Reference Material
- Martin Fowler, "Feature Toggles" — flag taxonomy and lifecycle framing
- Composes with chaos-engineering (kill switches as abort triggers) and argo-rollout-strategy (deployment-layer progressive delivery vs code-layer flag gating)

## Notes
- Every flag added should have a stated removal condition at creation time ("remove when rollout reaches 100% and holds for 2 weeks") — flags without an exit condition are the ones that become permanent debt.
- Don't let flag targeting rules become a second, undocumented authorization system — if a flag is effectively gating access by customer tier long-term, that's a permission flag and should be treated as intentional product config, not cleaned up as debt.
