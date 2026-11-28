# Skill and Agent Design Conventions

This records the conventions this repo has converged on while building out `skills/` and `.claude/agents/`, so they're written down once instead of only living in commit messages and chat history. Update this file when a new convention is established or an old one changes — don't let it go stale the way `README.md`'s skill list did before `skills/README.md` became the single source of truth.

## Skill vs. agent — the actual distinction

A **skill** (`skills/<name>/SKILL.md`) is passive: it activates when its `description` matches the conversation, and it's pure markdown guidance — no tool whitelist, no execution model of its own.

An **agent** (`.claude/agents/<name>.md`) is active: it's invocable by name via the `Agent` tool, carries its own `tools:` whitelist, and orchestrates — typically by loading one or more skills and adding guardrails (confirmation steps, output format, scope boundaries) around them.

Rule of thumb: if the thing you're building doesn't need a restricted tool list or a multi-skill workflow, it's a skill. Only reach for an agent when a skill alone can't express the needed restriction or orchestration. See `docs/agent-template.md` and `docs/skill-template.md` for the concrete formats.

## One job per skill, cross-linked both directions

Every skill should own one job and explicitly name what's out of scope in `## When Not to Use`, pointing at the specific skill that owns the adjacent job.

The link must go **both directions**. A one-directional reference is exactly the kind of drift this repo has hit in practice — `aws-eks-ecs-ops` originally duplicated `kubernetes-troubleshooting`'s entire pod-triage section instead of linking to it, and `aws-incident-response`/`incident-response` had no link between them at all despite both owning postmortem-adjacent steps. Both were only caught by a full manual repo audit, not by construction. `create-skill` now bakes the both-directions check into scaffolding a new skill, so it's enforced going in rather than caught after the fact.

## Cloud/tool-specific skills are a layer under generic ones, not a replacement

Where a generic skill and a cloud- or tool-specific skill cover overlapping ground (`kubernetes-troubleshooting` vs `aws-eks-ecs-ops`, `incident-response` vs `aws-incident-response`), the split is: the generic skill owns the framework/methodology (triage order, postmortem structure, escalation), and the specific skill owns the deep-dive evidence-gathering or integration-layer detail for that one platform. The specific skill feeds findings back into the generic one — it doesn't duplicate or replace it.

This generalizes to tool choice too: `aws-iac-cdk-cloudformation` and `terraform-authoring`/`terraform-review` cover the same job (author/review infra as code) for different tools. Neither should suggest switching tools mid-project — the boundary is "which IaC tool is this repo already using," not "which is better."

## `skills/README.md` is the single source of truth for the skill list

Root `README.md` had drifted out of sync with `skills/README.md` more than once (a partial, stale duplicate list). Root `README.md` now points at `skills/README.md` instead of maintaining a second copy. Don't reintroduce a second list anywhere — link to the index instead.

## One provenance note, not scattered disclaimers

When a skill is built from an external source repo (`aws/agent-toolkit-for-aws`, `antonbabenko/terraform-skill`, `dotnet/skills`), say so once — in the description or a single `Reference Material` line. Don't repeat "this is original content, not copied" as a disclaimer in multiple places; that was written into all five `dotnet-*` skills initially and had to be cleaned up as unused clutter. One clear note is enough.

## Meta-skills enforce these conventions going forward

`create-skill` and `create-custom-agent` exist specifically to bake the above rules into the scaffolding step (overlap check, both-direction cross-links, index update, single provenance note) rather than relying on a manual audit to catch drift after the fact. If a new convention gets established here, update those two skills to enforce it too.

## MCP: official first, read-only, named tools

Use a vendor's official MCP server when one exists; build a custom server only for a gap written down in its catalog entry. Don't call a community server official. Agents name each read tool in `tools:` instead of using wildcards. Write capabilities, if ever added, go in a separate server with separate credentials. `scripts/validate_repo.py` enforces the structural parts.

## What's deliberately not built yet

Validation CI now exists (`.github/workflows/ci.yml`). PR-triage bots, scheduled health-check agents and `authoring-github-workflows`-style YAML safety skills remain deferred — see `dotnet/skills`' `docs/design/pr-triage-workflows.md` and `docs/agentic-workflows.md` for what those look like.
