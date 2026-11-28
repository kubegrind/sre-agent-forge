---
name: create-custom-agent
description: Scaffold a new invocable Claude Code subagent under .claude/agents/<name>.md following this repo's format, and keep the agent table in README.md in sync. Use when the user wants to create a new agent, asks "how do I make an agent", or is about to hand-write a .claude/agents/*.md file from scratch.
---

# Create Custom Agent

Add a subagent that orchestrates existing skills under explicit limits.

## When to Use
- User wants a subagent the `Agent` tool can invoke by name
- User is about to hand-write a `.claude/agents/*.md` file
- User wants an existing skill wrapped with tool restrictions

## When Not to Use
- Passive guidance matched by description is enough, use create-skill instead

## Steps

1. **Confirm it should be an agent.** It needs a restricted tool list, a workflow across several skills, or an enforced output format. Otherwise write a skill.
2. **Create `.claude/agents/<name>.md`** from `docs/agent-template.md`. Use `.claude/agents/kubernetes-troubleshooter.md` as a worked example.
3. **Scope `tools` tightly.** A read-only agent gets `Read`, `Grep`, `Glob`, `Bash`, `Skill`, not `Edit` or `Write`. List each MCP tool by full name (`mcp__<server>__<tool>`), read tools only, no wildcards.
4. **Write real boundaries.** State what needs confirmation and what to do when evidence is missing.
5. **Reference skills.** Do not restate their steps.
6. **Add the agent to the table in `README.md`.** If it uses MCP, also update the table in `docs/architecture.md`.
7. **Validate** with the command in `docs/setup.md`.

## Reference Material
- `docs/agent-template.md`, `docs/contributing.md`

## Notes
- State handoffs to other skills or agents in the workflow.
