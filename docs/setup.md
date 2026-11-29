# Setup

## Requirements
- Claude Code
- For MCP servers: [uv](https://docs.astral.sh/uv/) and Python 3.11 or later, Docker (Terraform), Node.js (Argo CD, MCP Inspector)
- Read-only credentials for the systems you connect

## Use the skills in other projects
Link them into your user directory:

```bash
ln -s "$PWD/skills" ~/.claude/skills
```

```powershell
New-Item -ItemType SymbolicLink -Path "$env:USERPROFILE\.claude\skills" -Target "$PWD\skills"
```

## MCP servers
1. Copy `mcp/configs/claude-code.example.json` to `.mcp.json` at the repo root.
2. Delete the servers you do not use. An unset variable can stop a server from loading.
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

## Azure
Official Azure servers and skills need a few more steps: see [azure.md](azure.md).

## Windows
`.claude/skills` is a symlink. If Git wrote it as a text file, Claude Code finds no skills. Run:

```powershell
powershell -ExecutionPolicy Bypass -File scripts/fix-skills-link.ps1
```

It needs Developer Mode, and tells you if that is off.

If `UV_PYTHON` is set, `uv pip install` writes to that interpreter. Use `uv sync` and `uv run`, which use the project's own environment.
