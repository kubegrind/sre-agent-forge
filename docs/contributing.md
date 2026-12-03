# Contributing

1. Branch from `main`.
2. Make the change, and add a test if it changes code.
3. Run the [checks](#checks).
4. Open a pull request.

## Conventions

**Skills.** One job each. Name what is out of scope in "When Not to Use", and link adjacent skills in both directions. Notes must add something the steps do not say. State the source of adapted material once. `skills/README.md` is the only skill index. Format: [skill-template.md](skill-template.md).

**Agents.** Write an agent only for a restricted tool list, a workflow across skills, or an enforced output format; otherwise write a skill. List each agent in the root README. Format: [agent-template.md](agent-template.md).

**MCP.** Use the vendor's official server when one exists, and do not call a community server official. Add a catalog entry first. A server in `mcp/configs` also needs its rules in `scripts/server_rules.py`, otherwise validation fails. Agents may list only tools that are allowed there or named in the server's own configuration; read what a tool does before allowing it. Upstream skills are added to `skills/upstream.lock.json` after the [review](upstream-skills.md#add-a-skill), never copied. A custom server goes in `mcp/custom/<name>-mcp/`, modeled on `kubernetes-mcp`, with a README, lock file, tests and least-privilege permissions. If it runs commands on hosts, see the [security model](security.md#model) first.

**Code.** Comment only on what the code cannot say: constraints, security decisions, surprising behavior. Skill scripts use the standard library only.

## Checks

```bash
uv run --no-project --with pyyaml==6.0.4 python scripts/validate_repo.py
uv run --no-project --with pyyaml==6.0.4 --with pytest==9.2.0 pytest -q scripts
uv run --no-project python scripts/check_mcp_tools.py azure
uv run --no-project --with pyyaml==6.0.4 python scripts/check_mcp_policy.py linux-mcp
uv run --no-project --with pyyaml==6.0.4 python scripts/check_promql.py
python scripts/query_examples.py | dotnet run --project tests/kql
uv run --no-project python scripts/install_skills.py --all --scan
uvx ruff@0.17.6 check scripts skills tests
uvx ruff@0.17.6 format --check scripts skills tests

cd mcp/custom/kubernetes-mcp   # and the same in mcp/custom/docker-mcp
uv sync --locked
uv run ruff check . && uv run ruff format --check .
uv run pytest
```

The custom servers are separate packages, so `redaction.py` is copied between them. The validator fails if the copies differ: change both.

What is simulated and what runs against real systems is in [testing.md](testing.md). Scenarios in `tests/scenarios/` hold invented evidence. A test checks that the Signals table of the guide classifies each one, so add a scenario with each new signal.

PromQL in the observability skills is a named example: a comment with the name, then the query. `check_promql.py` needs Docker, or `PROMTOOL` with the path of promtool.

CI also builds and scans the image, checks the AAP server, runs the live tests, audits dependencies and scans for secrets. A weekly workflow reports upstream changes.
