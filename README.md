# SRE Agent Forge

Claude skills, MCP servers, and AI agents built for real DevOps and SRE work. This repo is the working toolkit behind kubegrind, covering Kubernetes, Terraform, ArgoCD, cloud infrastructure, and incident response.

## Structure

```
sre-agent-forge/
  skills/          Claude skills, one folder per skill, each with a SKILL.md
  mcp-servers/     MCP servers for internal tools and cloud APIs
  agents/          Agent workflows combining skills and MCP tools
  docs/            Architecture notes and setup guides
  examples/        Reference infrastructure examples
```

## Skills

Each skill lives in its own folder under `skills/` with a `SKILL.md` describing what it does, when it triggers, and how to use it. See `docs/skill-template.md` for the format.

## MCP Servers

Each server is a standalone project under `mcp-servers/` with its own dependencies and README. Servers follow the FastMCP pattern used in `kubegrind/aol-mcp-server`.

## Agents

Agent workflows under `agents/` combine one or more skills and MCP tools into a repeatable process, for example a deployment check agent or a log triage agent.

## Setup

See `docs/setup.md` for local development and testing instructions.

## Status

Active development. Built and maintained by Muhammad Arslan, Senior DevOps and Platform Engineer.
