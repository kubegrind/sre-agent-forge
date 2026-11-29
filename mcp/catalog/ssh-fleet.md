# SSH fleet

**Status:** Custom, planned. Not implemented. For read-only host diagnostics over SSH, use Red Hat's server: [linux.md](linux.md).

## Repository
None yet. Planned location: `mcp/custom/ssh-fleet-mcp`.

## Installation
Not available.

## Configuration
Not available. Hosts will come from a local inventory that is never committed.

## Authentication
Key-based SSH only, through an agent or a short-lived certificate, with strict host key checking.

## Capabilities
Planned and read-only: fixed diagnostics such as uptime, disk, memory, service status and bounded
journal reads. No free-form command tool.

## Permissions
A dedicated non-root account without sudo, with forced commands where practical.

## Security
A shell tool cannot be made read-only by filtering strings. Implementation is blocked until fixed
commands, argument validation, output limits and audit logging are designed.

## Related agents
Planned: `incident-responder`, `log-triage-agent`

## Related skills
`incident-response`, `runbook-automation`
