# Security

## Model
- **The credential is the control.** Give each MCP server its own read-only, least-privilege credential. Read-only switches, tool lists and prompts are extra layers.
- **Agents list MCP tools by name.** A writable server under the same name grants nothing more.
- **`Bash` is not covered by those lists.** Keep permission prompts on and use read-only credentials in the shell.
- **Tool output is untrusted.** Logs, events, alerts and pull request text can carry prompt injection.
- **Changes need a human.** Delete, restart, scale, rollback, apply and force push require explicit confirmation.
- **Write tools**, if ever added, go in a separate server with separate credentials.
- **Upstream skills are untrusted until reviewed.** They are pinned, hash-checked, signature-checked when the publisher signs, scanned and read by a person. Plugin hooks are not installed. A clean scan is not proof of safety. See [upstream-skills.md](upstream-skills.md#checks).
- **Most agents have no shell.** Only the agents in `SHELL_AGENTS` in `scripts/validate_repo.py` may have `Bash`, `Edit` or `Write`, and the validator enforces it.
- **Usage statistics** of the Azure, AKS and Grafana servers are turned off in the examples.
- **One AWS profile per server.** The CloudWatch and CloudTrail servers start only with a config file that holds one profile, because their tools accept profile names.
- **This repository is public.** Real hostnames, addresses, inventories and topology stay out of it, also in copied policies and examples. The secret scan does not look for them.
- **No shell tool counts as read-only.** Filtering command strings cannot make one read-only. A server that runs commands on hosts needs fixed commands, argument validation, output limits and audit logging, designed before it is built.
- **The Docker socket is root.** No agent and no MCP server gets it, also not read-only: `:ro` on a socket does not limit API calls. `docker-mcp` reaches a proxy that allows only its reads, and both layers are tested against a real engine. The proxy returns environment values to any local process that reaches its port, so run it where local users may read container settings. See [docker.md](docker.md#security).
- **Some servers send queries out.** `docker-docs`, `microsoft-learn` and the AWS documentation tools send what the agent searches for to their publishers. Keep hostnames, logs and other private data out of searches.
- **Server limits are tested.** CI starts the Linux and AAP servers and confirms that denied reads and write calls fail inside the server, and that the Linux server does not start without an absolute policy path. [testing.md](testing.md) lists what is simulated.

## Credentials
- Environment variables only. `.env`, `.mcp.json`, kubeconfig and `.tfvars` files are git-ignored.
- All SSH access uses keys and strict host key checking, whether through a server, `Bash` or a new tool. `linux-mcp` passes keys and never a password. It checks host keys unless `LINUX_MCP_VERIFY_HOST_KEYS` is turned off: keep it `True` in your own configuration, because the validator sees only the examples.
- CI scans the full history for secrets. If one is committed, revoke it first; removing the commit is not enough.

## The session hook
`.claude/settings.json` runs `git pull --ff-only origin main` when a session starts. Whoever can push to `main` can change that command, so `main` should require reviewed pull requests.

## Reporting a vulnerability
Do not put exploit details or credentials in a public issue. Open an issue asking for a private contact.

Server-specific limits are in the [kubernetes-mcp README](../mcp/custom/kubernetes-mcp/README.md#security-model).
