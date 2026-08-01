---
name: feature-flags-architect
description: Add, retire, and audit feature flags — rollout planning, kill-switch design, and flag debt/staleness cleanup. Covers flag taxonomy (release, ops, experiment, permission) and provider trade-offs (LaunchDarkly, GrowthBook, Statsig, Unleash, Flipt). Use when the user wants to ship something behind a flag, design a rollout plan, add a kill switch, or clean up stale flags.
---

# Feature Flags Architect

Use this skill for feature-flag-based progressive delivery and flag lifecycle management, as opposed to GitOps/canary-based progressive delivery (argo-rollout-strategy), which operates at the deployment/traffic-shifting layer rather than the code-branching layer.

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

1. **Classify the flag by type before creating it** — the type determines its expected lifetime and cleanup urgency:
   - **Release flag** — gates an in-progress feature during development/rollout. Short-lived by design; should be removed within days-to-weeks of full rollout.
   - **Ops flag** — a kill switch for a risky dependency or expensive operation. Long-lived intentionally; not debt.
   - **Experiment flag** — drives an A/B test. Lifetime bound to the experiment's duration; remove immediately when the experiment concludes, win or lose.
   - **Permission flag** — gates a feature by entitlement/plan tier. Long-lived intentionally, effectively a product configuration, not technical debt.

2. **Design the rollout plan before merging code behind the flag**: starting percentage/cohort, ramp schedule and the metric gate at each step, who has authority to pause/abort, and the rollback path (flip flag off — confirm this alone is sufficient, or does state need cleanup too).

3. **Build kill switches for genuinely risky operations** — a new external dependency, an expensive computation, anything that could need emergency disable without a deploy. A kill switch should default to the safe/off state on flag-system failure (fail closed for risky operations), not silently enable the risky path if the flag provider is unreachable.

4. **Audit for flag debt** on a regular cadence, not only when asked:
   - Release/experiment flags still present long after their rollout/experiment concluded — these are prime candidates for removal.
   - Flags with no recent evaluation traffic (dead code path, or already fully ramped and forgotten).
   - Flags with conflicting or unreachable targeting rules (a rule that can never match given the rule above it).
   - Flags nobody can explain the purpose of — undocumented flags accumulate as the highest-risk debt since removing them requires re-deriving intent from code archaeology.

5. **Provider choice, when asked, by actual requirements not feature checklist**:
   - **LaunchDarkly** — most mature, strongest targeting/experimentation, higher cost, good fit for orgs already running experimentation programs.
   - **GrowthBook** — open-source-friendly, strong on experimentation/stats, good fit for teams wanting self-hosted or lower cost with solid A/B testing.
   - **Statsig** — strong analytics/experimentation integration, good fit when flags and product analytics need to be tightly coupled.
   - **Unleash** — open-source, self-hostable, simpler feature set, good fit for ops/release flags without heavy experimentation needs.
   - **Flipt** — lightweight, self-hosted, good fit for simple on/off and percentage rollout without needing a full experimentation platform.

6. **Remove flags deliberately, not just flip them off.** "Fully rolled out" means: remove the flag check from code (both branches collapse to the winning path), remove the flag definition from the provider, and confirm no lingering references. Leaving a flipped-on flag in place indefinitely is exactly how flag debt accumulates.

## Scripts
- `scripts/flag_debt_scanner.py` (stdlib only) — classifies exported flag records as OK or DEBT using type-specific staleness rules (release flags past a rollout grace period, concluded experiments, zero-evaluation flags). Takes a JSON export from whatever provider is in use — see the script's docstring for the expected record shape. Example: `python scripts/flag_debt_scanner.py flags.json --as-of 2026-08-01`

## Reference Material
- Martin Fowler, "Feature Toggles" — flag taxonomy and lifecycle framing
- Composes with chaos-engineering (kill switches as abort triggers) and argo-rollout-strategy (deployment-layer progressive delivery vs code-layer flag gating)

## Notes
- A kill switch that fails open (stays enabled if the flag system is unreachable) defeats its own purpose for a risky operation — always design the failure mode explicitly.
- Every flag added should have a stated removal condition at creation time ("remove when rollout reaches 100% and holds for 2 weeks") — flags without an exit condition are the ones that become permanent debt.
- Don't let flag targeting rules become a second, undocumented authorization system — if a flag is effectively gating access by customer tier long-term, that's a permission flag and should be treated as intentional product config, not cleaned up as debt.
