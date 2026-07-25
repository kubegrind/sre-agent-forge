# Architecture

## Overview
This repo separates three layers.

**Skills** teach Claude how to think about a task, kubernetes troubleshooting, terraform review, incident response, and so on. Skills are markdown, no code execution.

**MCP servers** give Claude live access to real systems, AWS accounts, SSH fleet, ArgoCD, Datadog. Each server exposes a small set of well scoped tools.

**Agents** combine skills and MCP tools into a repeatable workflow, for example checking ArgoCD sync status across clusters then summarizing drift.

## Design principles
- Keep skills narrow and specific, one job per skill
- Keep MCP tools read heavy by default, write actions require explicit confirmation
- Never hardcode credentials, always use environment variables
- Every MCP server ships with its own README and tool list
- Agents document their dependencies clearly so they are easy to debug

## Security notes
- SSH access tools should use key based auth only
- Cloud MCP tools should use least privilege IAM roles scoped to read only where possible
- Any destructive action, delete, terminate, force push, must require explicit human confirmation in the agent flow
