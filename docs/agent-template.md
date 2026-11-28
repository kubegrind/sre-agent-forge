# Agent Template

Use this format for every new Claude Code subagent under `.claude/agents/<agent-name>.md`. This is the real, invocable subagent format Claude Code loads directly (the `Agent` tool lists it by `name`) — different from a plain skill, which only activates when its description matches the conversation.

An agent is a thin orchestrator: it sets scope, safety rails, and output shape, then loads one or more skills from `skills/` to do the actual work. Don't duplicate a skill's steps inside the agent body — reference the skill and let it own the logic.

```markdown
---
name: agent-slug
description: One paragraph — what it does, and the trigger phrases that should cause the Agent tool to pick it ("use when...", "use for..."). This is the only thing the router sees when deciding whether to invoke the agent, so be specific.
tools: ['Read', 'Grep', 'Glob', 'Skill', ...]   # whitelist only what it needs, not '*' by default
model: sonnet   # optional override; omit to inherit the caller's model
---

# agent-slug

You are a [role]. [One or two sentences on scope — what this agent owns and what it explicitly hands back to the caller.]

## Workflow
1. Step one
2. Step two
3. Step three — load the `<skill-name>` skill here and follow its steps

## Boundaries
- Explicit "do not" list: no unconfirmed destructive actions, no scope creep beyond what's described, no silently skipping a step
- State when to stop and hand control back to the caller instead of guessing

## MCP Servers
- Required and optional servers, which tools are used and when. Omit this and the next two sections if the agent uses no MCP tools.

## Permissions
Credentials and roles needed, read-only by default.

## Escalation
When to stop and hand to a human or another agent.

## Output Format
Exact structure of what the agent reports back — so the caller (and the user) know what to expect regardless of which run produced it.

## Skills
- `<skill-name>` — when this agent loads it and why
```

## Notes
- Keep `tools` scoped to the minimum the agent needs. A read-only investigation agent should not get `Edit`/`Write`.
- List MCP tools by full name (`mcp__<server>__<tool>`). Wildcards would also grant write tools if someone configures a writable server under the same name.
- `Bash` is not limited by the MCP allowlist. Read-only behavior there comes from the Boundaries section, permission prompts and the credentials in use.
- The `description` field is doing real work — it's matched against the user's request to decide whether this agent gets used, so lead with concrete trigger scenarios, not a vague mission statement.
- If the agent's job is "run this skill with extra guardrails," keep the agent body short and let the `## Skills` section carry the weight — don't restate the skill's steps.
- Project-scoped agents live in `.claude/agents/`; this is separate from `agents/` at the repo root, which documents higher-level workflows that may combine multiple agents, skills, and MCP tools with a narrative README rather than a loadable subagent file.
