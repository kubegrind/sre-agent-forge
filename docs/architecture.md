# Architecture

## Overview
This repo separates three layers.

**Skills** provide operational knowledge and workflows: Kubernetes troubleshooting, Terraform review, incident response, and so on. Skills are markdown; some ship small calculation scripts.

**MCP servers** provide access to live systems and tools. Each server exposes a small set of well scoped tools.

**Agents** orchestrate investigations and workflows by combining skills and MCP tools.

```mermaid
flowchart TD
    U[User] --> A[Agents<br/>orchestrate and report]
    A --> S[Agent Skills<br/>knowledge and method]
    A --> T[MCP Tools<br/>named, read-only]
    S -. which evidence to gather .-> T
    T --> O[Official MCP Servers]
    T --> C[Custom MCP Servers<br/>gaps only]
    O --> P[Infrastructure and Platforms]
    C --> P
    A -- proposed change --> H{Human confirms}
    H -- executes --> P
```

Official and custom servers are peers: a tool call goes to one or the other. Official servers are preferred, and a custom server only fills a specific gap recorded in `mcp/catalog/`.

## Kubernetes request path

```mermaid
flowchart LR
    G[Agent] -->|stdio| V[Validate input]
    V --> N[Namespace allowlist]
    N --> W[GET-only path allowlist]
    W --> R[Kubernetes RBAC]
    R --> F[Field selection]
    F --> X[Redact, sanitize, limit]
    X --> G
```

## Which agent uses what

| Agent | MCP servers |
|---|---|
| `kubernetes-troubleshooter` | `kubernetes-mcp`, `argocd` |
| `incident-responder` | `kubernetes-mcp`, `grafana`, `argocd`, `github`, `aws-mcp` |
| `log-triage-agent` | `kubernetes-mcp`, `grafana`, `aws-mcp` |
| `terraform-engineer` | `terraform`, `github`, `aws-mcp` |
| `security-auditor` | `github` |

## Design principles
- Keep skills narrow and specific, one job per skill
- Keep MCP tools read only by default, write actions require explicit confirmation
- Put any future write tools in a separate server with separate credentials
- Never hardcode credentials, always use environment variables
- Every MCP server ships with its own README and tool list
- Agents document their dependencies clearly so they are easy to debug

## Security notes
- The credential is the control. Read-only switches, tool lists and prompts are extra layers
- Agents list MCP tools by name, so a writable server under the same name does not grant more
- Agents also have `Bash`, which those lists do not restrict. Run them with read-only credentials and keep permission prompts on
- Tool output such as logs, events and pull request text is untrusted and may carry prompt injection
- SSH access tools should use key based auth only
- Cloud MCP tools should use least privilege IAM roles scoped to read only where possible
- Any destructive action, delete, terminate, force push, must require explicit human confirmation in the agent flow
