# SRE Agent Forge

Claude skills, MCP servers, and AI agents built for real DevOps and SRE work. This repo is the working toolkit behind kubegrind, covering Kubernetes, Terraform, ArgoCD, cloud infrastructure, and incident response.

## Structure

```
sre-agent-forge/
  skills/          Claude skills, one folder per skill, each with a SKILL.md
  .claude/agents/  Invocable Claude Code subagents (thin orchestrators over skills/)
  mcp/             MCP catalog, example configs, custom servers
  agents/          Narrative agent workflow docs, may compose multiple .claude/agents/*.md
  scripts/         Repository validation, run in CI
  docs/            Architecture notes, setup guides, skill/agent templates
```

## Skills

Each skill lives in its own folder under `skills/` with a `SKILL.md` describing what it does, when it triggers, and how to use it. See `docs/skill-template.md` for the format and `skills/README.md` for the current list.

## MCP Servers

Skills provide operational knowledge, MCP servers provide access to live systems, and agents orchestrate both. Official servers come first; custom ones fill named gaps.

- `mcp/catalog/` documents GitHub, AWS, Terraform, Grafana, Argo CD, Docker, Cloudflare, Coolify and Kubernetes integrations
- `mcp/custom/kubernetes-mcp/` is a working read-only Kubernetes server and the reference for new ones
- `mcp/configs/` holds a read-only example configuration

See `mcp/README.md` to start and `docs/architecture.md` for the design. Everything is read-only by default; production changes need explicit human confirmation.

## Agents

`.claude/agents/*.md` are real, invocable Claude Code subagents — thin orchestrators that load one or more skills under guardrails. See `docs/agent-template.md` for the format and `agents/README.md` for the current list and any higher-level workflow docs that compose multiple agents/skills/MCP tools together.

## Setup

See `docs/setup.md` for local development and testing instructions.

## Status

Active development. Built and maintained by Muhammad Arslan, Senior DevOps and Platform Engineer.
