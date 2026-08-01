---
name: create-skill
description: Scaffold a new skill under skills/<name>/SKILL.md following this repo's format, and keep skills/README.md and cross-links in sync. Use when the user wants to add a new skill, asks "how do I add a skill", or is about to hand-write a SKILL.md from scratch instead of using the repo's own convention.
---

# Create Skill

Use this skill to scaffold a new skill correctly the first time, instead of hand-writing a `SKILL.md` and forgetting the index/cross-link steps — this repo has drifted that way twice already (stale `skills/README.md`, leftover self-referential notes in a skill's Reference Material section) and both were caught only by a manual full-repo audit.

## When to Use
- User wants to add a new skill to this repo
- User is about to write a `SKILL.md` by hand without checking `docs/skill-template.md` first
- User pulled a skill/plugin from an external repo and wants it adapted into this repo's format

## When Not to Use
- Scaffolding a Claude Code subagent (`.claude/agents/*.md`), use create-custom-agent instead — a skill is passive guidance loaded by description match, an agent is an invocable orchestrator with a tool whitelist
- Editing an existing skill's content, just edit the file directly

## Steps

1. **Check for overlap first.** Read `skills/README.md`'s live list and grep existing `SKILL.md` files for the same domain. If an existing skill already covers most of the ground, extend it or add a cross-link instead of creating a near-duplicate — this repo has hit real overlap bugs before (e.g. an AWS container-ops skill originally duplicated the generic Kubernetes-troubleshooting skill's entire pod-triage section).

2. **Create `skills/<name>/SKILL.md`** following the exact structure already in use across this repo (see any existing skill, e.g. `skills/kubernetes-troubleshooting/SKILL.md`, as the concrete reference — `docs/skill-template.md` has the abstract shape):
   ```markdown
   ---
   name: <name>
   description: One paragraph — what it covers and concrete trigger phrases ("use when..."). This is what the router matches against, be specific not vague.
   ---

   # <Title>

   One or two sentence framing of the skill's job and its boundary.

   ## When to Use
   - Concrete trigger scenarios

   ## When Not to Use
   - Adjacent scenarios that belong to a different skill, name it explicitly

   ## Steps
   Numbered, each step actionable and specific to this domain — not generic advice.

   ## Reference Material
   External docs/tools this skill assumes or points to.

   ## Notes
   Edge cases, gotchas, explicit "don't do X" guardrails.
   ```
   The `name:` frontmatter value must exactly match the folder name — this repo's audits check that invariant.

3. **Cross-link both directions.** For every adjacent skill identified in step 1, add a line to this skill's "When Not to Use" pointing to it, AND add a line to that other skill's "When Not to Use" pointing back here. One-directional links are exactly the drift this repo has caught and fixed before.

4. **Update `skills/README.md`.** Add one line under the right category heading (or a new heading if this is a new domain), matching the existing terse style: `` - `<name>`, short comma-free description ``.

5. **Update `README.md` at repo root only if it currently duplicates the skill list** — as of the last cleanup it should just point to `skills/README.md` instead of maintaining a second copy; if you find it's drifted back into a duplicate list, fix that instead of adding to both.

6. **Add a `scripts/` subdirectory only if the skill needs a deterministic calculation** (error-budget math, threshold derivation, a debt/staleness scan over structured data) rather than judgment — stdlib-only Python, referenced from a `## Scripts` section with an example invocation. Most skills are judgment/analysis tasks and don't need one; don't add a script just to look thorough.

7. **Sanity check before finishing**: does the `description` field actually contain trigger phrases a real user request would match, not just a mission statement? Does every "use X instead" reference an actual existing folder name (not a typo, not an aspirational skill)? If a script was added, does it actually run (smoke-test it) and avoid non-ASCII characters in `print()` output that garble on a default Windows console encoding?

## Reference Material
- `docs/skill-template.md` — abstract format spec
- `skills/README.md` — live index, source of truth for what exists
- Any existing `SKILL.md` — the concrete style reference, more informative than the abstract template alone
- `skills/slo-architect/scripts/` — a concrete example of the scripts/ convention

## Notes
- Don't invent a new section structure — consistency across skills is what lets a full-repo audit be fast; a skill with a different shape is the thing that gets missed next time.
- A skill with no "When Not to Use" entries is a smell — it means either the domain is too broad (should be split) or the overlap check in step 1 was skipped.
- If the new skill is built from an external source repo, say so once in the description or a Reference Material line, but don't scatter repeated "this is original content, not copied" disclaimers through the file — one clear provenance note is enough, the rest is noise.
