# Skill Template

Use this format for every new skill under `skills/<skill-name>/SKILL.md`.

```markdown
# Skill Name

## Description
One or two sentences describing what this skill does and when Claude should use it. Be specific about trigger words and situations.

## When to Use
- Situation one
- Situation two
- Situation three

## When Not to Use
- Situation that looks similar but is out of scope

## Steps
1. Step one
2. Step two
3. Step three

## Reference Material
Links to internal docs, runbooks, or examples this skill draws on.

## Notes
Edge cases, gotchas, or lessons learned from real incidents.
```

Keep each skill focused on one job. Split large skills into smaller ones rather than building one skill that tries to cover everything.

## Optional: scripts/

If a skill needs a deterministic calculation (error-budget math, blast-radius scoping, threshold derivation) rather than judgment, put it in a stdlib-only Python script under `skills/<skill-name>/scripts/`, not in prose the model re-derives every run. Reference it from the skill's `## Scripts` section with an example invocation. Only add a script when the computation is genuinely deterministic and worth getting exactly right every time — most skills in this repo are judgment/analysis tasks and don't need one.
