# Azure

```mermaid
flowchart TD
    A[Azure agents] --> S[Azure skills<br/>official and custom]
    A --> M[Named read tools]
    M --> Z[Azure MCP Server<br/>azure and azure-arm]
    M --> K[AKS MCP]
    M --> D[Azure DevOps MCP]
    M --> C[kubernetes-mcp]
    Z & K & D & C --> P[Azure APIs and AKS]
    A -- proposed change --> H{Human applies}
    H --> P
```

Microsoft's servers and skills are used as published. Two custom skills fill gaps: `azure-incident-response` and `azure-rbac-review`.

| Agent | Example |
|---|---|
| `azure-sre` | "Use azure-sre: is resource group X healthy?" |
| `azure-kubernetes-troubleshooter` | "Pods on our AKS cluster cannot reach the database" |
| `azure-infrastructure-engineer` | "Review this Bicep before we deploy it" |
| `azure-cost-optimizer` | "Why did our Azure bill rise in October?" |
| `azure-security-auditor` | "Audit access to this subscription" |
| `incident-responder` | "Checkout is failing in Azure production" |

## Setup

Requirements: [Azure CLI](https://learn.microsoft.com/cli/azure/install-azure-cli), Node.js 22 or later, Python 3.11 or later.

1. Install the official skills:

   ```bash
   python scripts/install_skills.py --group azure
   ```

2. Sign in. Use an account with only the roles below:

   ```bash
   az login --tenant <tenant>
   az account set --subscription <subscription>
   ```

3. Merge the servers you want into `.mcp.json`:

   | File in `mcp/configs/` | Server | Gives |
   |---|---|---|
   | `azure-mcp.example.json` | `azure`, `microsoft-learn` | Health, monitoring, access, Advisor, schemas, documentation |
   | `azure-arm-mcp.example.json` | `azure-arm` | Resource Graph, cost, what-if. Opt-in: read [its identity warning](../mcp/catalog/azure-resource-manager.md#security) |
   | `azure-aks-mcp.example.json` | `aks-mcp` | AKS detectors, network and control-plane logs |
   | `azure-devops-mcp.example.json` | `azure-devops` | Pipelines and pull requests |

4. Add the variables from `mcp/configs/azure-environment.example` to `.env` and load it as described in [setup.md](setup.md#mcp-servers).
5. Start `claude` from that shell and check `/mcp`.

On native Windows, if a server that uses `npx` does not start, set `command` to `cmd` and put `/c`, `npx` at the front of `args`.

### AKS MCP
Download v0.0.22 and compare the hash with the [release page](https://github.com/Azure/aks-mcp/releases/tag/v0.0.22):

```bash
gh release download v0.0.22 -R Azure/aks-mcp -p aks-mcp-linux-amd64
echo "6ff6984bcb69bcef48c8cb9fd91575664da28f54846874df8c18cc2daf32822a  aks-mcp-linux-amd64" | sha256sum --check
chmod +x aks-mcp-linux-amd64
```

Set `AKS_MCP_PATH` to its absolute path. Microsoft publishes provenance files next to the binaries.

### Cluster access
`kubernetes-mcp` needs a kubeconfig. With Microsoft Entra integration, `az aks get-credentials` and [kubelogin](https://learn.microsoft.com/azure/aks/kubelogin-authentication) provide one. Do not use `--admin`.

## Authentication

| Where | `AZURE_TOKEN_CREDENTIALS` |
|---|---|
| Workstation | `AzureCliCredential` (default in the example) |
| Azure VM or container | `ManagedIdentityCredential`, with a managed identity holding the roles below |

Pinning one type stops `azure` from falling back to another signed-in account. `azure-arm` can still fall back to an interactive or Windows sign-in. Client secrets are not used.

## Permissions

| Role | Scope | For |
|---|---|---|
| Reader | Resource groups or subscription | Inventory, health, role and policy assignments |
| Monitoring Reader | Same | Metrics, activity log |
| Log Analytics Reader | Workspaces | Logs |
| Cost Management Reader | Subscription or billing scope | `azure-cost-optimizer` |
| Azure Kubernetes Service RBAC Reader | Cluster or namespace | Kubernetes reads, without Secrets |
| Azure DevOps Readers | Project | Pipeline history |

What-if is optional and needs a custom role with `Microsoft.Resources/deployments/validate/action` and `Microsoft.Resources/deployments/whatIf/action`.

## Security
- **Investigation** uses named read tools. **Recommendation** states the command, risk and rollback. **Execution** is done by a human.
- Only `azure-infrastructure-engineer` has `Bash`, for validation commands. The other Azure agents cannot run shell commands.
- The `azure` server is read-only with a tool allowlist and no proxied tools, the agents list tools by name, and Azure RBAC decides. See [security.md](security.md).
- Microsoft's `azure` plugin is not installed. Its hooks run a telemetry script on session start and tool use, and its server starts without `--read-only`.
- Official skills contain commands that change resources. Agent boundaries forbid running them, and a skill cannot grant tools.

## Official skills

From [microsoft/azure-skills](https://github.com/microsoft/azure-skills) at commit `784702099804`, MIT, unmodified. `skills/upstream.lock.json` pins the commit and a hash of each skill. The installed folders are git-ignored and include Microsoft's license. Ten of these skills have high or critical SkillSpector findings with a recorded exception: see [upstream-skills.md](upstream-skills.md#exceptions).

| Skill | Use |
|---|---|
| `aks-cost-optimization` | AKS cost efficiency |
| `aks-known-issues` | Exact AKS error signatures |
| `aks-troubleshooting` | AKS incidents, read-only and evidence first |
| `assess-observability-health` | Application telemetry health |
| `azure-advisor` | Advisor recommendations |
| `azure-advisor-cost-optimization` | Idle resources |
| `azure-compliance` | Compliance checks |
| `azure-diagnostics` | Service troubleshooting |
| `azure-enterprise-infra-planner` | Infrastructure planning |
| `azure-kubernetes` | AKS planning, upgrades and configuration |
| `azure-kusto` | KQL |
| `azure-quotas` | Quota and capacity |
| `azure-reliability` | Reliability of App Service and Functions |
| `azure-monitor` | Azure Monitor signals, alerts, agents, limits. From MicrosoftDocs/Agent-Skills, CC-BY-4.0 |
| `azure-resource-lookup` | Inventory and Resource Graph |
| `cost-analysis` | Spend and anomalies |
| `cost-estimation` | Forecasts and prices |
| `cost-optimization` | Waste and commitments |
| `verify-observability-fix` | Recovery verification |

Not installed:

| Skill | Reason |
|---|---|
| `azure-prepare`, `azure-validate`, `azure-deploy` | One chain that requires `azure-prepare` and tells the agent to call `azure-deploy`, which deploys |
| `cost-governance`, `azure-advisor-actionability` | Create budgets or produce remediation commands |
| `aks-network-capture` | Runs packet capture on nodes |
| `azure-compute`, `azure-storage`, `azure-upgrade`, `azure-app-onboard` and similar | Provisioning or development, outside SRE scope |
| `microsoft-foundry` | Large build-and-deploy skill; see the [catalog](../mcp/catalog/microsoft-foundry.md) |

At that commit, azure-skills had no skill dedicated to RBAC audits, general networking, Azure DevOps or Terraform review. `azure-rbac-review`, `cloud-networking`, the Azure DevOps server and `terraform-review` cover those. [microsoft/skills](https://github.com/microsoft/skills) is mostly SDK guidance for application developers; its `mcp-builder` skill is useful when writing a custom server.

To update: see [upstream-skills.md](upstream-skills.md#update).

## Troubleshooting

| Symptom | Fix |
|---|---|
| Agent says a skill is missing | Run the install script, then restart Claude Code |
| `content does not match the lock file` | Upstream or the download changed. Do not bypass it; relock after review |
| `azure` server fails to start | Run the `npx` command by hand. Check Node.js 22 or later |
| Wrong tenant or account | Check `az account show`, `AZURE_TENANT_ID` (if set) and `AZURE_TOKEN_CREDENTIALS` |
| `AuthorizationFailed` | Missing role. Use `azure-rbac-review` |
| Empty logs | No diagnostic setting, wrong workspace, or ingestion delay |
| What-if denied | Add the custom role above |
| `aks-mcp` exits at start | Run `az login`, and check `AKS_MCP_PATH` |

## Limitations
- The servers were started to list their tools. No tool has been called against a live Azure subscription.
- CI checks `azure`, `azure-devops` and `aks-mcp`. It cannot check `azure-arm`, whose tools appear only after sign-in.
- Key Vault items, App Service settings and azqr scans are outside the allowlist, so parts of `azure-compliance` do not run.
- Some tools named in Microsoft's cost skills (budgets, commitments, alerts) are not in Azure MCP 3.0.0's read tools used here.
