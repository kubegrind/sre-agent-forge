# Agent Template

`.claude/agents/<agent-name>.md`. `name` must equal the file name.

```markdown
---
name: agent-name
description: What it does and when to pick it. This is all the router sees.
tools: ['Read', 'Grep', 'Glob', 'Skill']
---

# agent-name

One or two sentences on scope.

## Workflow
1. Load the `<skill-name>` skill and follow its steps

## Boundaries
- What needs confirmation, and what to do when evidence is missing

## MCP Servers
- Required and optional servers, and what each is used for

## Permissions
Credentials and roles needed

## Escalation
When to stop and hand over

## Output Format
Exact structure of the report

## Skills
- `<skill-name>` — when it is loaded
```

- Omit MCP Servers, Permissions and Escalation if the agent uses no MCP tools.
- Grant the fewest tools possible. A read-only agent gets no `Edit` or `Write`.
- List MCP tools by full name, read tools only, no wildcards.
- `model` is optional; omit it to inherit the caller's model.
