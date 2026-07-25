# Agents

Each folder here is one agent workflow combining skills and MCP tools. Structure:

```
agents/
  <agent-name>/
    README.md, what it does, what it depends on, how to run it
```

## Planned agents
- deployment-agent, checks ArgoCD sync status then reports drift
- log-triage-agent, pulls logs across services and summarizes root cause
- cost-audit-agent, scans AWS spend weekly and flags anomalies
