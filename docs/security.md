# Security

## Model
- **The credential is the control.** Give each MCP server its own read-only, least-privilege credential. Read-only switches, tool lists and prompts are extra layers.
- **Agents list MCP tools by name.** A writable server under the same name grants nothing more.
- **`Bash` is not covered by those lists.** Keep permission prompts on and use read-only credentials in the shell.
- **Tool output is untrusted.** Logs, events, alerts and pull request text can carry prompt injection.
- **Changes need a human.** Delete, restart, scale, rollback, apply and force push require explicit confirmation.
- **Write tools**, if ever added, go in a separate server with separate credentials.
- **Downloaded skills are pinned.** Official Azure skills are hash-checked against a lock file, and their plugin hooks are not installed.

## Credentials
- Environment variables only. `.env`, `.mcp.json`, kubeconfig and `.tfvars` files are git-ignored.
- SSH access, when added, is key-based.
- CI scans the full history for secrets. If one is committed, revoke it first; removing the commit is not enough.

## The session hook
`.claude/settings.json` runs `git pull --ff-only origin main` when a session starts. Whoever can push to `main` can change that command, so `main` should require reviewed pull requests.

## Reporting a vulnerability
Do not put exploit details or credentials in a public issue. Open an issue asking for a private contact.

Server-specific limits are in the [kubernetes-mcp README](../mcp/custom/kubernetes-mcp/README.md#security-model).
