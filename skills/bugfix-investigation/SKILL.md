---
name: bugfix-investigation
description: Investigate a reported bug to a confirmed root cause before writing any fix. Use whenever the user reports a bug, an unexpected behavior, or asks "why is X happening" — as opposed to a code quality/security review of code that isn't reported broken, or a live production incident with user impact.
---

# Bugfix Investigation

Use this skill to root-cause a specific reported bug before touching code. The failure mode this prevents: jumping straight to a plausible-looking fix that patches a symptom instead of the actual cause.

## When to Use
- User reports a bug, crash, or unexpected behavior in existing code
- User asks "why is X happening" or "why doesn't Y work"
- About to propose a fix for something without having traced the actual code path yet

## When Not to Use
- Reviewing code that isn't reported broken (architecture, security, resilience audit), use the relevant code-review-* skill instead
- A live production incident with user impact and urgency driving mitigation-first response, use incident-response instead — that skill's "stabilize before you understand" ordering is deliberately different from this one's "understand before you fix"
- The root cause is already confirmed and the user just wants the fix implemented, skip straight to writing it

## Steps

1. **Reproduce or trace before theorizing.** Get the exact reported behavior, input, and expected vs actual output. If reproducible, reproduce it. If not, trace the code path a report describes using Grep/Read rather than guessing from the bug description alone.

2. **Form 2-3 concrete hypotheses** about root cause, each naming a specific file/function/condition — not vague categories like "probably a race condition."

3. **Test each hypothesis by reading the relevant code**, not by trial-and-error editing. Confirm or rule out each one with evidence (the actual line, the actual condition, the actual data flow) before moving to the next.

4. **State the confirmed root cause explicitly** before proposing a fix: what specifically causes the observed behavior, and why the code path leads there. If multiple hypotheses remain plausible after reading the code, say so rather than picking one arbitrarily — ask for more information (logs, a specific input) if it would resolve the ambiguity.

5. **Propose the minimal fix** that addresses the confirmed root cause — not a broader refactor, not defensive code around the symptom. If the fix is non-trivial or touches shared code, get confirmation on the root cause before writing it.

6. **Verify the fix actually addresses the traced cause**, not just that the reported symptom stops appearing — a symptom can disappear for the wrong reason (e.g. an unrelated change reordering execution) and resurface later.

## Reference Material
- Grep/Read for tracing, TodoWrite for multi-step investigations where the hypothesis list is long enough to lose track of.

## Notes
- Don't write or edit code until the root cause is confirmed — a fix based on an untested hypothesis is a guess wearing a diff.
- "It works now" is not the same as "I know why it was broken" — the latter is what this skill produces.
- For a bug that turns out to have real user-facing production impact while you're investigating, switch to incident-response's mitigate-first ordering rather than continuing a leisurely root-cause trace.
