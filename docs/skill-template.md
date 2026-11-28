# Skill Template

`skills/<skill-name>/SKILL.md`. `name` must equal the folder name.

```markdown
---
name: skill-name
description: What it covers, plus the phrases and situations that should trigger it.
---

# Skill Name

One sentence on scope.

## When to Use
- Concrete situation

## When Not to Use
- Adjacent situation, use other-skill instead

## Steps
1. Actionable step

## Output Format
Optional. What the result must contain.

## Reference Material
- Links this skill relies on

## Notes
- Gotchas the steps do not already cover
```

Add `scripts/` only for a deterministic calculation. Use the standard library, and give an example call under `## Scripts`.
