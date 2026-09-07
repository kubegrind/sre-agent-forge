---
name: runbook-automation
description: Author and structure runbooks so an agent can automatically discover, match, and execute them during a live incident instead of a human hunting for the right doc — machine-readable trigger conditions, ordered steps with explicit safe-to-automate vs human-approval-required markers, and a mismatch/fallback path. Use when the user wants to write a runbook an agent will follow, asks why the agent didn't apply an existing runbook during an incident, or wants existing free-text runbooks converted into an agent-actionable format.
---

# Runbook Automation

Use this skill to make runbooks something an agent can find and execute correctly, not just a doc a human reads. A runbook written as prose for a human is not automatically usable by an agent mid-incident — this skill covers the structure that closes that gap.

## When to Use
- Writing a new runbook that an incident-response or troubleshooting agent should be able to match and follow automatically
- Converting an existing free-text/wiki runbook into a structured, agent-actionable format
- Diagnosing why an agent didn't apply an existing runbook during a real incident (usually a matching or structure problem, not a model failure)
- Deciding which steps in a runbook are safe for an agent to execute unattended versus which need human confirmation

## When Not to Use
- Live incident triage itself (what's broken, mitigate, root-cause), use incident-response or aws-incident-response — this skill is about making the runbook they consult usable by an agent, not the triage flow itself
- Writing the postmortem after the incident, use incident-response's postmortem structure — a runbook is a standing artifact reused across incidents, a postmortem is a one-time record of a specific incident
- Designing alerting/alarm coverage, use aws-observability-monitoring — that skill covers when an alarm should name a runbook; this skill covers what makes the runbook itself usable once named

## Steps

1. **Define the trigger condition machine-readably.** Not "when checkout is slow" but a concrete, matchable condition: alert name/ID, symptom signature (error pattern, metric threshold breach), or the exact user phrasing that should surface this runbook. An agent matches on this field first — vague triggers are why agents miss applicable runbooks.

2. **Scope the runbook to one failure mode.** A runbook covering "checkout service problems" broadly is worse than three runbooks each covering one specific failure signature — narrow scope is what makes automated matching reliable instead of guesswork.

3. **Structure steps as an ordered list with explicit preconditions.** Each step states what to check or do, and what output confirms it worked before moving to the next step. An agent following prose paragraphs will skip or reorder steps a numbered, precondition-gated list keeps it honest on.

4. **Mark every step safe-to-automate or human-approval-required.** Read-only diagnostic steps (check a metric, describe a resource, tail a log) are typically safe to automate. Anything that mutates state (restart, scale, rollback, delete, failover) requires explicit human confirmation before execution — the runbook format should make this distinction impossible to miss, not buried in prose.

5. **Include a fallback/mismatch path.** State what the agent should do if the observed symptoms partially match but a key precondition fails (e.g. the described error pattern is present but the suspected root cause doesn't check out) — escalate to a human with what was ruled out, rather than forcing the runbook to conclusion on a partial match.

6. **Version and date every runbook**, and require a note on what changed and why on each edit — a stale runbook that no longer matches the current architecture is worse than no runbook, because it produces confident wrong actions instead of an honest "no match found."

7. **Test the match, not just the content.** Before trusting a runbook in production, run the actual trigger condition text through the agent and confirm it retrieves this runbook over similar ones — a well-written runbook that never gets matched is functionally the same as not having one.

## Output Format
When authoring or converting a runbook, produce it as:
```
Trigger: <matchable condition>
Scope: <the single failure mode this covers>
Preconditions: <what must be true for this runbook to apply>
Steps:
  1. [safe-to-automate|human-approval-required] <action> — confirms via <expected output>
  2. ...
Fallback: <what to do on partial match>
Version: <date>, <what changed>
```

## Reference Material
- Pattern generalized from Tracer-Cloud/opensre's runbook-aware reasoning (agent reads and automatically applies runbooks during incident response).
- [Google SRE Book — Effective Troubleshooting](https://sre.google/sre-book/effective-troubleshooting/) — the underlying troubleshooting-as-hypothesis-testing model this structure is built to support.

## Notes
- A runbook an agent can't reliably match is worse than no runbook — it creates false confidence that automation exists when it doesn't; prefer a narrow, well-matched runbook over a broad one that sometimes fires wrong.
- Never let a runbook's safe-to-automate marking override the incident-response skill's confirmation requirement for destructive actions — this skill's classification feeds that gate, it doesn't bypass it.
- If no runbook matches, say so explicitly and fall back to first-principles triage rather than forcing a partial match to look like a hit.
