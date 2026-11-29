# Linux

**Status:** Official. Published by Red Hat (RHEL Lightspeed).

## Repository
https://github.com/rhel-lightspeed/linux-mcp-server (PyPI `linux-mcp-server` 1.8.0, Apache-2.0).

## Installation
`uvx` downloads the pinned version. Python 3.13 and OpenSSH client configuration are needed on the machine that runs it, nothing on the hosts.

## Configuration
Server name `linux-mcp` in [linux-mcp.example.json](../configs/linux-mcp.example.json).

1. Copy [linux-mcp-policy.example.yaml](../configs/linux-mcp-policy.example.yaml), list your hosts, and set `LINUX_MCP_POLICY_PATH` to its absolute path. The example allows only `*.example.com`, so nothing works until you do this.
2. Set `LINUX_MCP_USER`.
3. Connect once with `ssh` to record each host key. Unknown host keys are refused.

## Authentication
SSH with an agent or the key from your SSH configuration. The server does not search `~/.ssh` for keys.

## Capabilities
| Tools | State |
|---|---|
| `get_system_information`, `get_cpu_information`, `get_memory_information`, `get_disk_usage`, `get_hardware_information`, `list_block_devices`, `list_directories`, `list_processes`, `get_process_info`, `list_services`, `get_service_status`, `get_service_logs`, `get_journal_logs`, `get_network_interfaces`, `get_network_connections`, `get_listening_ports`, `pcp_list_metrics`, `pcp_query_metrics`, `pcp_performance_summary` | Used by `linux-sre` |
| `pcp_guide` | Available, not used |
| `read_file`, `read_log_file`, `list_files` | Denied by the policy, not listed by any agent |
| `run_script` toolset | Off |

All exposed tools are marked read-only by the server.

## Permissions
A dedicated account without root and without sudo. `systemd-journal` group membership for logs.

## Security
- `read_file` can read any file the account can read. The server still lists it, and the policy rejects the call. `scripts/check_mcp_policy.py` proves it in CI.
- `LINUX_MCP_HOST_MODE=remote-only`: no tool runs on your workstation.
- Redaction is on and best effort. Process arguments and logs can still hold secrets.
- Commands stop after 30 seconds. Ask for bounded log lines; output limits for other tools are the server's own.
- Keep `stdio`. The HTTP transport needs its own authorization setup.
- With no policy file, stdio allows every tool on every host. Do not remove `LINUX_MCP_POLICY_PATH`.
- Dependencies are resolved as of a fixed date, and not locked by hash.
- The server was not connected to a live host here.

## Related agents
`linux-sre`

## Related skills
`linux-troubleshooting`, `red-hat-diagnostics`, `red-hat-product-lifecycle`, `red-hat-cve-explainer`
