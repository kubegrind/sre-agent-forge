---
name: create-custom-agent
description: Scaffold a new invocable Claude Code subagent under .claude/agents/<name>.md following this repo's format, and keep agents/README.md's live subagent list in sync. Use when the user wants to create a new agent, asks "how do I make an agent", or is about to hand-write a .claude/agents/*.md file from scratch.
---

# Create Custom Agent

Use this skill to scaffold a new Claude Code subagent correctly — the invocable kind under `.claude/agents/`, not the narrative workflow docs under `agents/`. Getting the two confused is the exact mixup this repo had before `docs/agent-template.md` existed: `agents/` originally only described unbuilt workflow READMEs, with no format for a real loadable subagent at all.

## When to Use
- User wants to create a new Claude Code subagent (the kind the `Agent` tool can invoke by name)
- User is about to hand-write a `.claude/agents/*.md` file without checking `docs/agent-template.md` first
- User wants an existing skill wrapped with guardrails/tool restrictions as an invocable agent

## When Not to Use
- The user wants a skill (passive guidance matched by description), not an agent (active orchestrator with a tool whitelist), use create-skill instead
- The user wants a narrative multi-agent workflow doc under `agents/<name>/README.md` rather than a single loadable subagent — write that directly, it doesn't need scaffolding since it's prose, not a spec'd file format

## Steps

1. **Confirm it should be an agent, not just a skill.** An agent is justified when the task needs: a restricted tool whitelist (e.g. read-only investigation), a multi-step workflow that loads more than one skill in sequence, or explicit boundaries/output-format enforcement beyond what a skill's own "Steps"/"Notes" sections give. If none of those apply, a skill alone is simpler and sufficient.

2. **Create `.claude/agents/<name>.md`** following the format in `docs/agent-template.md` and the concrete example at `.claude/agents/kubernetes-troubleshooter.md`:
   ```markdown
   ---
   name: <name>
   description: One paragraph — what it does and the trigger phrases that should cause it to be picked. This is the only thing the router sees.
   tools: ['Read', 'Grep', ...]   # whitelist only what it needs
   ---

   # <name>

   You are a [role]. [Scope — what this agent owns, what it hands back to the caller.]

   ## Workflow
   Numbered steps; name the skill(s) to load and when.

   ## Boundaries
   Explicit "do not" list — especially anything destructive or irreversible needing confirmation first.

   ## Output Format
   Exact structure of what gets reported back.

   ## Skills
   - `<skill-name>` — when loaded and why
   ```

3. **Scope `tools` tightly.** A read-only investigation agent gets `Read`/`Grep`/`Glob`/`Bash`/`Skill`, not `Edit`/`Write`. Don't default to a broad tool list "to be safe" — the whitelist is the safety mechanism.

4. **Write the Boundaries section like a real guardrail, not filler.** At minimum: what needs explicit user confirmation before executing (anything destructive/irreversible), and what the agent should do when it can't get a piece of evidence (say so, don't fabricate) rather than guessing.

5. **Wire in existing skills rather than restating their steps.** If `kubernetes-troubleshooting` already has the triage steps, the agent's Workflow section should say "load `kubernetes-troubleshooting` and follow its steps," not duplicate them — the agent is a thin orchestrator, the skill owns the logic.

6. **Update `agents/README.md`.** Add one line under "Live subagents" naming the file and what it wraps, in the same style as the existing `kubernetes-troubleshooter` entry.

## Reference Material
- `docs/agent-template.md` — format spec and rationale
- `.claude/agents/kubernetes-troubleshooter.md` — concrete worked example
- `agents/README.md` — live index and the agents-vs-workflow-docs distinction

## Notes
- If the agent uses MCP, list each tool by full name in `tools` (`mcp__<server>__<tool>`, no wildcards), list only read tools, and add the `MCP Servers`, `Permissions` and `Escalation` sections from `docs/agent-template.md`. `scripts/validate_repo.py` checks this.
- Don't create an agent that just re-describes a single skill with no added guardrail or tool restriction — that's a skill wearing an agent costume, use create-skill instead.
- If the agent needs to hand off to another skill or agent mid-task (e.g. root cause turns out to be a different domain), say so explicitly in Workflow rather than leaving the boundary implicit.
