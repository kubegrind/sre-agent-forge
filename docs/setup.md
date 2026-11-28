# Setup

## Requirements
- Claude Code or Claude Desktop
- Python 3.11 or later and [uv](https://docs.astral.sh/uv/) for Python MCP servers
- Docker for the Terraform server; Node.js for the Argo CD server and MCP Inspector
- Read-only credentials for the systems you connect

## Use the MCP servers
1. Copy `mcp/configs/claude-code.example.json` to `.mcp.json` at the repo root. It is git-ignored.
2. Delete the servers you do not need. A missing environment variable can stop a server from loading.
3. Copy `mcp/configs/env.example` to `.env`, fill it in, and load it into the shell. Both snippets skip blank values, which would otherwise override defaults such as `KUBECONFIG`:

   ```bash
   set -a; . <(grep -E '^[A-Z0-9_]+=.' .env); set +a
   ```

   ```powershell
   Get-Content .env | Where-Object { $_ -match '^\w+=.' } | ForEach-Object {
     $name, $value = $_ -split '=', 2
     Set-Item "Env:$name" $value
   }
   ```

4. Start `claude` from that shell, approve the project servers, and check them with `/mcp`.

Keep the server names from the example: agents refer to tools as `mcp__<server>__<tool>`.
Credentials and minimum permissions are in `mcp/catalog/`.

## Work on a Python MCP server

```bash
cd mcp/custom/kubernetes-mcp
uv sync --locked
uv run pytest
uv run ruff check .
npx @modelcontextprotocol/inspector@2.17.0 uv run kubernetes-mcp
```

`uv sync` and `uv run` use the project's own `.venv`. Avoid `uv pip install` when `UV_PYTHON` is set:
it installs into that interpreter. Never install into the system Python. See
`mcp/custom/kubernetes-mcp/README.md` for pip, Docker, Kubernetes and troubleshooting.

## Validate the repository

```bash
uv run --no-project --with pyyaml==6.0.4 python scripts/validate_repo.py
```

It checks skills, agent frontmatter, the MCP catalog, example configs and local links. CI runs it too.

## Windows: `.claude/skills`
`.claude/skills` is a symlink. If Git wrote it as a text file, enable Developer Mode and run:

```powershell
git config core.symlinks true
Remove-Item .claude/skills
git checkout -- .claude/skills
```

## Adding a new skill
1. Create a folder under `skills/`
2. Add a `SKILL.md` following `docs/skill-template.md`
3. Test triggering with real prompts before committing

## Adding a new MCP server
1. Check for an official server first, and add an entry under `mcp/catalog/`
2. If a gap remains, create `mcp/custom/<name>-mcp/`, using `kubernetes-mcp` as the reference
3. Include a README, a lock file, tests and least-privilege permissions
4. Never commit real credentials, use `.env` and keep it in `.gitignore`

## Adding a new agent
1. Create `.claude/agents/<name>.md` following `docs/agent-template.md`
2. Document which skills and MCP tools it depends on
3. Add it to `agents/README.md`
