# Security

## Model
- **The credential is the control.** Give each MCP server its own read-only, least-privilege credential. Read-only switches, tool lists and prompts are extra layers.
- **Agents list MCP tools by name.** A writable server under the same name grants nothing more.
- **`Bash` is not covered by those lists.** Keep permission prompts on and use read-only credentials in the shell.
- **Tool output is untrusted.** Logs, events, alerts and pull request text can carry prompt injection.
- **Changes need a human.** Delete, restart, scale, rollback, apply and force push require explicit confirmation.
- **Write tools**, if ever added, go in a separate server with separate credentials.
- **Upstream skills are untrusted until reviewed.** They are pinned, hash-checked, signature-checked when the publisher signs, scanned and read by a person. Plugin hooks are not installed. A clean scan is not proof of safety. See [upstream-skills.md](upstream-skills.md#checks).
- **Agents for hosts, Ansible, GPU workloads and monitoring have no shell.** `linux-sre`, `ansible-automation-engineer`, `ai-inference-sre` and `observability-sre` have no `Bash`, `Edit` or `Write`, and the validator enforces it.
- **Usage statistics** of the Azure, AKS and Grafana servers are turned off in the examples.
- **One AWS profile per server.** The CloudWatch and CloudTrail servers start only with a config file that holds one profile, because their tools accept profile names.
- **Server limits are tested.** CI starts the Linux and AAP servers and confirms that denied reads and write calls fail inside the server, and that the Linux server does not start without an absolute policy path. [testing.md](testing.md) lists what is simulated.

## Credentials
- Environment variables only. `.env`, `.mcp.json`, kubeconfig and `.tfvars` files are git-ignored.
- SSH access through `linux-mcp` uses keys and checks host keys.
- CI scans the full history for secrets. If one is committed, revoke it first; removing the commit is not enough.

## The session hook
`.claude/settings.json` runs `git pull --ff-only origin main` when a session starts. Whoever can push to `main` can change that command, so `main` should require reviewed pull requests.

## Reporting a vulnerability
Do not put exploit details or credentials in a public issue. Open an issue asking for a private contact.

Server-specific limits are in the [kubernetes-mcp README](../mcp/custom/kubernetes-mcp/README.md#security-model).
