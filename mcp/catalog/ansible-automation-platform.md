# Ansible Automation Platform

**Status:** Official, technology preview. Published by Ansible (Red Hat).

## Repository
https://github.com/ansible/aap-mcp-server at commit `174a08018c31b69279f1bfb2ed245ab57c86abd2` (Apache-2.0). The repository has no releases or tags.

## Installation
Node.js 22 or later. Build the pinned commit:

```bash
git clone https://github.com/ansible/aap-mcp-server.git
cd aap-mcp-server
git checkout 174a08018c31b69279f1bfb2ed245ab57c86abd2
npm ci --ignore-scripts
npm run build
cp /path/to/sre-agent-forge/mcp/configs/aap-mcp.yaml .
BASE_URL=https://aap.example.com node dist/index.js
```

Do not set `ALLOW_WRITE_OPERATIONS`, which overrides the file. Check the start message: `Write operations: DISABLED`.

## Configuration
Server name `aap-mcp` in [aap-mcp.example.json](../configs/aap-mcp.example.json), which uses the only toolset in [aap-mcp.yaml](../configs/aap-mcp.yaml). Set `AAP_MCP_URL` if the server is not on `http://localhost:3000`.

## Authentication
An AAP token with read scope in `AAP_READ_TOKEN`, sent with each request. The server forwards it to AAP.

## Capabilities
| Tools | State |
|---|---|
| Status, configuration, instance groups, mesh, metrics, feature flags | Enabled |
| Organizations, users, teams, role definitions and assignments | Enabled |
| Execution environments, projects, inventories, job and workflow templates | Enabled |
| Jobs, job events, host summaries | Enabled |
| Every create, update, delete, launch, relaunch, cancel and ad hoc command | Not generated, because writes are off |
| Credentials, settings, host variables, host lists, authenticators, activity streams, schedules, raw job output, relaunch reads | Not in the toolset |

## Permissions
A user with only the Platform Auditor role.

## Security
- Three layers: the server generates read operations only, the toolset names 24 tools, and the AAP role decides. `scripts/check_mcp_policy.py` starts the built server with a stub AAP and confirms the first two.
- The tools carry no read-only annotation, so a client cannot see that they are safe.
- **The server listens on all interfaces without TLS.** Run it on your own machine behind a firewall, or behind a TLS proxy.
- Job data includes extra variables, and user lists include names and addresses. Keep secrets in AAP credentials, not in extra variables.
- AAP skills that read credentials, settings or activity streams report those parts as not assessed.
- Telemetry is sent only if an analytics key is set. None is set here.
- Tested only against a stub, see [testing](../../docs/testing.md). Not connected to a real AAP.

## Related agents
`ansible-automation-engineer`

## Related skills
`aap-platform-health-check`, `aap-pre-upgrade-readiness`, `aap-supportability-assessment`, `aap-validate-deployment-topology`, `aap-effective-access-review`
