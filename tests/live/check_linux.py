"""Runs inside the client container of run_linux.py. Every call reaches a real host over SSH."""

from __future__ import annotations

import sys
import tempfile

sys.path.insert(0, "/repo/scripts")

import check_mcp_tools  # noqa: E402
from signals import classify  # noqa: E402

GUIDE = "skills/linux-troubleshooting/SKILL.md"
HOST = "host.example.com"
CANARY = "EXAMPLE-CANARY-VALUE-1"
READS = [
    ("get_system_information", {}, "Debian"),
    ("get_cpu_information", {}, ""),
    ("get_memory_information", {}, ""),
    ("get_disk_usage", {}, "/full"),
    ("list_block_devices", {}, ""),
    ("list_directories", {"path": "/etc"}, "systemd"),
    ("list_processes", {}, "sshd"),
    ("get_process_info", {"pid": 1}, "systemd"),
    ("list_services", {}, "ssh"),
    ("get_service_status", {"service_name": "ssh"}, "active (running)"),
    ("get_service_logs", {"service_name": "broken", "lines": 20}, "broken"),
    ("get_network_interfaces", {}, "lo"),
    ("get_network_connections", {}, ""),
    ("get_listening_ports", {}, "22"),
]
DENIED = [
    ("read_file", {"path": "/etc/hostname"}, HOST, "Authorization denied"),
    ("read_log_file", {"log_path": "/var/log/dpkg.log"}, HOST, "Authorization denied"),
    ("list_files", {"path": "/etc"}, HOST, "Authorization denied"),
    ("get_disk_usage", {}, "other.internal", "Authorization denied"),
    ("get_disk_usage", {}, "localhost", "only run tools on remote"),
    ("get_disk_usage", {}, "nokey.example.com", ""),
]


def main() -> int:
    problems = []
    with (
        tempfile.TemporaryDirectory() as home,
        check_mcp_tools.Session(check_mcp_tools.find_server("linux-mcp"), home) as session,
    ):

        def call(name: str, arguments: dict, host: str = HOST) -> tuple[bool, str]:
            params = {"name": name, "arguments": {**arguments, "host": host}}
            result = session.call("tools/call", params)
            text = " ".join(part.get("text", "") for part in result.get("content", []))
            return not result.get("isError"), text

        for name, arguments, expected in READS:
            ok, text = call(name, arguments)
            if not ok or expected not in text:
                problems.append(f"{name}: failed on a real host: {text[:160]}")
        for name, arguments, host, expected in DENIED:
            ok, text = call(name, arguments, host)
            if ok or expected not in text:
                problems.append(f"{name} on {host}: not denied")

        _, text = call("get_disk_usage", {})
        line = next((row for row in text.splitlines() if "/full" in row), "")
        if "Disk space or inodes exhausted" not in classify(GUIDE, line):
            problems.append(f"a full filesystem is not classified: {line!r}")
        _, text = call("get_service_status", {"service_name": "broken"})
        if classify(GUIDE, text) != ["Failed systemd service"]:
            problems.append(f"a failed service is not classified: {classify(GUIDE, text)}")
        _, text = call("get_service_status", {"service_name": "ssh"})
        if classify(GUIDE, text):
            problems.append(f"a healthy service is classified: {classify(GUIDE, text)}")
        for name, arguments in (
            ("get_service_logs", {"service_name": "canary", "lines": 20}),
            ("get_journal_logs", {"unit": "canary.service"}),
        ):
            ok, text = call(name, arguments)
            if not ok or "password" not in text:
                problems.append(f"{name}: the canary line was not read")
            if CANARY in text:
                problems.append(f"{name}: a password was not redacted")
    print(
        "\n".join(problems)
        or f"linux-mcp: {len(READS)} reads and {len(DENIED)} denials on a real host."
    )
    return bool(problems)


if __name__ == "__main__":
    sys.exit(main())
