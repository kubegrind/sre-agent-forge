# MCP

```
catalog/   One page per integration: source, setup, permissions, security
configs/   Example Claude Code configuration and environment variables
custom/    Servers built here
```

- Choose an integration: [catalog](catalog/README.md)
- Configure it: [docs/setup.md](../docs/setup.md#mcp-servers)
- Upstream skills: [docs/upstream-skills.md](../docs/upstream-skills.md)
- CloudWatch and Azure Monitor: [docs/cloud-monitoring.md](../docs/cloud-monitoring.md)
- Prometheus and Grafana: [docs/observability.md](../docs/observability.md)
- Azure: [docs/azure.md](../docs/azure.md)
- Security rules: [docs/security.md](../docs/security.md)
- Build one: [docs/contributing.md](../docs/contributing.md), modeled on [kubernetes-mcp](custom/kubernetes-mcp/README.md)

Planned: [ssh-fleet](catalog/ssh-fleet.md) and [kubegrind](catalog/kubegrind.md). Datadog is under consideration; check for an official server first.
