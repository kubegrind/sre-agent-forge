"""Compare what collect.py read before and after the faults with the linux-troubleshooting signals.

python tests/live/aws/check_hosts.py BASELINE.json FAULTS.json
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "scripts"))

from signals import classify  # noqa: E402

GUIDE = "skills/linux-troubleshooting/SKILL.md"
DISK, CPU = "Disk space or inodes exhausted", "CPU saturation"
MEMORY, SERVICE = "Memory pressure", "Failed systemd service"
DNS, NETWORK = "DNS failure", "Network path failure"
DENIED = ("read_file", "read_log_file", "list_files")
# PCP is an optional package that these images do not include.
MAY_FAIL = (*DENIED, "pcp_performance_summary")


def logs(unit: str) -> str:
    return f'get_service_logs {{"service_name": "sre-{unit}", "lines": 30}}'


def status(unit: str) -> str:
    return f'get_service_status {{"service_name": "sre-{unit}"}}'


EXPECTED = {
    "get_cpu_information": {CPU},
    "get_disk_usage": {DISK},
    logs("enospc"): {DISK, SERVICE},
    logs("oom"): {MEMORY, SERVICE},
    logs("dns"): {DNS, SERVICE},
    logs("network"): {NETWORK, SERVICE},
    logs("broken"): {SERVICE},
    logs("canary"): set(),
    status("broken"): {SERVICE},
    status("canary"): set(),
}


def check(baseline: dict, faults: dict) -> tuple[list[str], int]:
    problems, count = [], 0
    for phase, data in (("baseline", baseline), ("faults", faults)):
        for host, calls in data.items():
            for key, result in calls.items():
                name = key.split(" ")[0]
                count += 1
                if name in DENIED and "Authorization denied" not in result["text"]:
                    problems.append(f"{phase} {host} {key}: not denied")
                elif result["error"] and name not in MAY_FAIL:
                    problems.append(f"{phase} {host} {key}: failed: {result['text'][:120]}")
                if "CANARY-VALUE" in result["text"]:
                    problems.append(f"{phase} {host} {key}: a password was not redacted")
    for host, calls in baseline.items():
        for key, result in calls.items():
            found = classify(GUIDE, result["text"])
            if found:
                problems.append(f"baseline {host} {key}: healthy host classified as {found}")
    for host, calls in faults.items():
        for key, expected in EXPECTED.items():
            found = set(classify(GUIDE, calls[key]["text"]))
            if found != expected:
                problems.append(f"faults {host} {key}: expected {expected}, found {found}")
        kernel = next(v["text"] for k, v in calls.items() if '"kernel"' in k)
        if MEMORY not in classify(GUIDE, kernel):
            problems.append(f"faults {host}: the OOM kill is not found in the kernel log")
    return problems, count


def main(argv: list[str]) -> int:
    baseline, faults = (json.loads(Path(p).read_text(encoding="utf-8")) for p in argv)
    problems, count = check(baseline, faults)
    print("\n".join(problems) or f"{count} calls on {len(faults)} real hosts match the signals.")
    return bool(problems)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
