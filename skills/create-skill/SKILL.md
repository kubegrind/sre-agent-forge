---
name: create-skill
description: Scaffold a new skill under skills/<name>/SKILL.md following this repo's format, and keep skills/README.md and cross-links in sync. Use when the user wants to add a new skill, asks "how do I add a skill", or is about to hand-write a SKILL.md from scratch instead of using the repo's own convention.
---

# Create Skill

Add a skill that matches this repo's format and index.

## When to Use
- User wants to add a new skill to this repo
- User is about to write a `SKILL.md` by hand
- User wants a skill from another repo adapted to this one

## When Not to Use
- Scaffolding a Claude Code subagent, use create-custom-agent instead
- Editing an existing skill, edit the file directly

## Steps

1. **Check for overlap.** Read `skills/README.md` and grep existing skills for the same domain. Extend an existing skill if it covers most of the ground.
2. **Create `skills/<name>/SKILL.md`** from `docs/skill-template.md`. `name` must equal the folder name. Use `skills/kubernetes-troubleshooting/SKILL.md` as a worked example.
3. **Write the description for matching.** It needs phrases a real request would contain, not a mission statement.
4. **Cross-link both ways.** For each adjacent skill, add a "When Not to Use" line in both files.
5. **Update `skills/README.md`** with one line: `- <name>, short description`.
6. **Add `scripts/` only for a deterministic calculation.** Standard library only, ASCII output, with an example call under `## Scripts`. Run it.
7. **Validate** with the command in `docs/setup.md`.

## Reference Material
- `docs/skill-template.md`, `docs/contributing.md`
- `skills/slo-architect/scripts/` for a script example

## Notes
- No "When Not to Use" entries usually means the domain is too broad or step 1 was skipped.
- State the source of adapted material once.
