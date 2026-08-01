---
name: chaos-engineering
description: Plan, run, and learn from chaos engineering experiments — fault injection, gamedays, resilience testing. Covers steady-state definition, blast-radius scoping, abort criteria, and turning experiment results into a postmortem-style writeup. Use when the user wants to design a chaos experiment, run a gameday, test blast radius, or asks about tools like Chaos Mesh, Litmus, Gremlin, or AWS Fault Injection Simulator.
---

# Chaos Engineering

Use this skill to design and run a deliberate failure-injection experiment safely, as opposed to reacting to an unplanned incident (incident-response) or reviewing resilience patterns already in code (code-review-resilience).

## When to Use
- User wants to design or run a chaos experiment or gameday
- User asks about fault-injection tooling (Chaos Mesh, Litmus, Gremlin, AWS FIS, Chaos Toolkit)
- User wants to validate a blast-radius assumption or an abort criterion before running a real test
- User wants to turn a chaos experiment's results into a shareable writeup

## When Not to Use
- An actual unplanned production incident is happening, use incident-response or aws-incident-response instead — this skill is for deliberate, planned experiments only
- Reviewing whether existing code has sound retry/circuit-breaker/timeout patterns without running anything, use code-review-resilience instead
- The experiment specifically targets a Kubernetes Operator's reconcile loop under failure, cross-reference kubernetes-operator for what's being targeted

## Steps

1. **Define steady state first, before designing any failure.** Steady state is a measurable, normal-operation baseline (e.g. "p99 latency under 200ms, error rate under 0.1%, checkout completion rate above 98%") — not a vague "the system works." Without a steady-state definition, there's nothing to compare against after the experiment.

2. **Form a hypothesis**, not just a failure to inject: "If we kill the primary database connection, we expect the app to fail over within 10s and steady state to hold within 30s." A chaos experiment without a hypothesis is just breaking things, not learning from them.

3. **Scope the blast radius deliberately**, smallest first:
   - Start with the smallest blast radius that can still test the hypothesis (one pod, one AZ, a canary slice of traffic) — not the whole production fleet on the first run.
   - State explicitly what's in scope and what's protected (e.g. "targets service X's replicas only, does not touch the shared database cluster").
   - Expand blast radius only after a smaller-scope run succeeds and the abort path is proven to work.

4. **Define abort criteria before starting**, not during. Name the specific signal that triggers an immediate stop (steady-state metric breaches a hard threshold, error budget burn exceeds X, a human calls it) and confirm the mechanism to actually stop the experiment works (kill switch, rollback, traffic shift) — test the abort path itself if this is a new tooling setup, don't assume it works.

5. **Run the experiment during a window with people watching**, never unattended on a first run for a new failure mode. Have the rollback/abort action ready to execute, not something to figure out mid-experiment.

6. **Compare against steady state and write it up.** Did the system degrade as hypothesized, better, or worse? If worse than hypothesized, that's the most valuable finding — a real resilience gap, not a confirmed assumption. Structure the writeup like a lightweight postmortem: hypothesis, what was injected, blast radius, observed vs expected behavior, gaps found, follow-up actions with owners.

## Scripts
- `scripts/blast_radius_calculator.py` (stdlib only) — two subcommands: `scope` converts a fleet size + target percentage into a concrete unit count and warns if a first-run experiment exceeds the recommended radius ceiling; `deviation` compares an observed metric against the steady-state baseline and reports whether abort criteria are met. Example: `python scripts/blast_radius_calculator.py scope --fleet-size 200 --radius-pct 5 --first-run`

## Reference Material
- Principles of Chaos Engineering (chaosprinciples.org) — steady-state and hypothesis-driven experiment design
- Tooling: Chaos Mesh and Litmus (Kubernetes-native), Gremlin (managed/commercial), AWS Fault Injection Simulator (AWS-native), Chaos Toolkit (tool-agnostic experiment format)
- Composes with feature-flags-architect (a kill switch/flag is often the fastest abort mechanism) and kubernetes-operator (operators and their reconcile loops are common chaos targets)

## Notes
- Never run a chaos experiment against production without an agreed abort path and someone actively watching — this is a destructive-capable action even when scoped small.
- A failed hypothesis (system degraded worse than expected) is a successful experiment — it found a real gap. Don't treat "the hypothesis was wrong" as the experiment failing.
- Gamedays (scheduled, team-wide chaos exercises) need a facilitator separate from the person injecting failure, so there's always someone tracking whether abort criteria are being hit in real time.
