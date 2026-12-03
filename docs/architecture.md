# Architecture

```mermaid
flowchart TD
    U[User] --> A[Agents]
    A --> S[Skills]
    A --> T[MCP tools]
    S -. which evidence to gather .-> T
    T --> O[Official MCP servers]
    T --> C[Custom MCP servers]
    O --> P[Infrastructure and platforms]
    C --> P
    A -- proposed change --> H{Human confirms}
    H -- applies --> P
```

| Layer | Role | Location |
|---|---|---|
| Skill | Knowledge, loaded when its description matches. Markdown, sometimes with a small script | `skills/` |
| Agent | Named orchestrator with a tool list, workflow, boundaries and output format | `.claude/agents/` |
| MCP server | Access to a live system through a small set of tools | `mcp/` |

An agent references skills instead of repeating them. Cloud-specific skills sit under generic ones: `kubernetes-troubleshooting` owns the method, `aws-eks-ecs-ops` owns the AWS detail. Upstream skills are installed from pinned commits instead of being copied here; see [upstream-skills.md](upstream-skills.md).

Official MCP servers are preferred. A custom server fills a gap recorded in the [catalog](../mcp/catalog/README.md).

## Agent dependencies

| Agent | MCP servers |
|---|---|
| `kubernetes-troubleshooter` | `kubernetes-mcp`, `argocd`, `cloudwatch` |
| `incident-responder` | `kubernetes-mcp`, `grafana`, `argocd`, `github`, `aws-mcp`, `cloudwatch`, `cloudtrail`, `azure`, `azure-arm`, `azure-devops`, `microsoft-learn` |
| `log-triage-agent` | `kubernetes-mcp`, `grafana`, `aws-mcp` |
| `observability-sre` | `prometheus`, `grafana`, `cloudwatch`, `cloudtrail`, `aws-mcp`, `azure`, `microsoft-learn`, `kubernetes-mcp`, `argocd`, `github` |
| `linux-sre` | `linux-mcp`, `cloudwatch` |
| `docker-sre` | `docker-mcp`, `docker-docs`, `azure` |
| `ansible-automation-engineer` | `aap-mcp` |
| `ai-inference-sre` | `kubernetes-mcp`, `grafana` |
| `terraform-engineer` | `terraform`, `github`, `aws-mcp` |
| `security-auditor` | `github` |
| `azure-sre`, `azure-cost-optimizer`, `azure-security-auditor` | `azure`, `azure-arm`, `microsoft-learn` |
| `azure-kubernetes-troubleshooter` | `kubernetes-mcp`, `aks-mcp`, `azure`, `azure-arm`, `microsoft-learn` |
| `azure-infrastructure-engineer` | `azure`, `azure-arm`, `azure-devops`, `microsoft-learn` |

## Kubernetes request path

```mermaid
flowchart LR
    G[Agent] -->|stdio| V[Validate input]
    V --> N[Namespace allowlist]
    N --> W[GET-only path allowlist]
    W --> R[Kubernetes RBAC]
    R --> F[Field selection]
    F --> X[Redact and limit]
    X --> G
```

## Docker request path

```mermaid
flowchart LR
    G[Agent] -->|stdio| V[Validate input]
    V --> L[Label scope]
    L --> W[GET-only path and query allowlist]
    W --> P[Socket proxy: GET allowlist]
    P --> S[(Docker socket)]
    S --> F[Field selection]
    F --> X[Redact, limit, audit]
    X --> G
```

The proxy holds the socket; `docker-mcp` never does. See [docker.md](docker.md#security).

The security model is in [security.md](security.md).
