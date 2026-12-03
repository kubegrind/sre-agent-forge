# Setup

## Requirements
- Claude Code
- For MCP servers: [uv](https://docs.astral.sh/uv/) and Python 3.11 or later, Docker (Terraform, and the socket proxy of `docker-mcp`), Node.js (Argo CD, MCP Inspector)
- Read-only credentials for the systems you connect

## Use in other projects
From the repo root, link the agents and skills into your user directory. Skip a link if that path already exists, and copy the folders you want into it instead.

```bash
mkdir -p ~/.claude
ln -s "$PWD/skills" ~/.claude/skills
ln -s "$PWD/.claude/agents" ~/.claude/agents
```

```powershell
New-Item -ItemType Directory -Force "$env:USERPROFILE\.claude" | Out-Null
New-Item -ItemType SymbolicLink -Path "$env:USERPROFILE\.claude\skills" -Target "$PWD\skills"
New-Item -ItemType SymbolicLink -Path "$env:USERPROFILE\.claude\agents" -Target "$PWD\.claude\agents"
```

MCP servers are configured per project. Add `--scope user` to `claude mcp add` to have one everywhere, and use an absolute path after `--directory`.

## MCP servers
1. Copy `mcp/configs/claude-code.example.json` to `.mcp.json` at the repo root.
2. Delete the servers you do not use. An unset variable can stop a server from loading. To add servers from another example file, copy their entries into `mcpServers`.
3. Copy `mcp/configs/env.example` to `.env`, fill it in, and load it. Both snippets skip blank values, which would otherwise override defaults such as `KUBECONFIG`:

   ```bash
   set -a; . <(grep -E '^[A-Z0-9_]+=.' .env); set +a
   ```

   ```powershell
   Get-Content .env | Where-Object { $_ -match '^\w+=.' } | ForEach-Object {
     $name, $value = $_ -split '=', 2
     Set-Item "Env:$name" $value
   }
   ```

4. Start `claude` from that shell, approve the project servers, and check `/mcp`.

Keep the server names from the example; agents refer to tools as `mcp__<server>__<tool>`. Permissions for each server are in the [catalog](../mcp/catalog/README.md). Running, testing and deploying the Kubernetes server is in its [README](../mcp/custom/kubernetes-mcp/README.md).

## CloudWatch and Azure Monitor
See [cloud-monitoring.md](cloud-monitoring.md#aws-setup).

## Prometheus and Grafana
See [observability.md](observability.md#setup).

## Linux and Ansible Automation Platform
Copy `mcp/configs/ansible-linux-environment.example` values into `.env`. `LINUX_MCP_POLICY_PATH` must be an absolute path: earlier versions had a relative default, and the server now refuses to start without it. Then follow the pages for [Linux](../mcp/catalog/linux.md) and [AAP](../mcp/catalog/ansible-automation-platform.md).

## Docker
Start the read-only socket proxy, then copy the entries of `mcp/configs/docker-mcp.example.json` and the values of `mcp/configs/docker-environment.example`. See [docker.md](docker.md#quick-start).

## Upstream skills
`python scripts/install_skills.py` lists the groups. See [upstream-skills.md](upstream-skills.md).

## Azure
Official Azure servers and skills need a few more steps: see [azure.md](azure.md).

## Windows
`.claude/skills` is a symlink. If Git wrote it as a text file, Claude Code finds no skills. Run:

```powershell
powershell -ExecutionPolicy Bypass -File scripts/fix-skills-link.ps1
```

It needs Developer Mode, and tells you if that is off.

If `UV_PYTHON` is set, `uv pip install` writes to that interpreter. Use `uv sync` and `uv run`, which use the project's own environment.
