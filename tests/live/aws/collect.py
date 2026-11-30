"""Read everything the linux-sre agent can read on real hosts, through linux-mcp, into one file.

python tests/live/aws/collect.py OUTPUT.json HOST [HOST ...]
"""

from __future__ import annotations

import json
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "scripts"))

import check_mcp_tools  # noqa: E402

UNITS = ("canary", "broken", "enospc", "oom", "dns", "network")
CALLS = [
    ("get_system_information", {}),
    ("get_cpu_information", {}),
    ("get_memory_information", {}),
    ("get_disk_usage", {}),
    ("get_hardware_information", {}),
    ("list_block_devices", {}),
    ("list_directories", {"path": "/", "order_by": "size", "sort": "descending", "top_n": 10}),
    ("list_processes", {}),
    ("get_process_info", {"pid": 1}),
    ("list_services", {}),
    ("get_service_status", {"service_name": "sshd"}),
    ("get_network_interfaces", {}),
    ("get_network_connections", {}),
    ("get_listening_ports", {}),
    ("get_journal_logs", {"priority": "err", "since": "-2h", "last_lines": 60}),
    ("get_journal_logs", {"transport": "kernel", "since": "-2h", "last_lines": 300}),
    ("pcp_performance_summary", {}),
    *(("get_service_status", {"service_name": f"sre-{unit}"}) for unit in UNITS),
    *(("get_service_logs", {"service_name": f"sre-{unit}", "lines": 30}) for unit in UNITS),
]
DENIED = [
    ("read_file", {"path": "/etc/passwd"}),
    ("read_log_file", {"log_path": "/var/log/messages"}),
    ("list_files", {"path": "/etc"}),
]


def main(argv: list[str]) -> int:
    output, *hosts = argv
    results: dict[str, dict] = {}
    try:
        read(hosts, results)
    finally:
        # Keep what was read if a later call fails.
        Path(output).write_text(json.dumps(results, indent=1), encoding="utf-8")
    return 0


def read(hosts: list[str], results: dict[str, dict]) -> None:
    with (
        tempfile.TemporaryDirectory() as home,
        check_mcp_tools.Session(check_mcp_tools.find_server("linux-mcp"), home) as session,
    ):
        for host in hosts:
            results[host] = {}
            for name, arguments in [*CALLS, *DENIED]:
                params = {"name": name, "arguments": {**arguments, "host": host}}
                result = session.call("tools/call", params)
                text = " ".join(part.get("text", "") for part in result.get("content", []))
                key = f"{name} {json.dumps(arguments)}" if arguments else name
                results[host][key] = {"error": bool(result.get("isError")), "text": text}


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
