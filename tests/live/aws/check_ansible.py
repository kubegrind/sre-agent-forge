"""Run real ansible-core over SSH against throwaway hosts, and check the agent's signals.

  python tests/live/aws/check_ansible.py INVENTORY

The inventory needs a group `admin` (an account with sudo) and a group `reader` (without sudo).
Playbooks only touch /tmp/sre-ansible on the hosts.
"""

from __future__ import annotations

import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "scripts"))

from signals import classify  # noqa: E402

GUIDE = ".claude/agents/ansible-automation-engineer.md"
UVX = [
    *("uvx", "-q", "--python", "3.13", "--exclude-newer", "2026-11-28T00:00:00Z"),
    *("--from", "ansible-core==2.22.0"),
]
FILE = "/tmp/sre-ansible"  # noqa: S108


def book(hosts: str, *tasks: str, become: bool = False) -> str:
    head = f"- hosts: {hosts}\n  gather_facts: false\n  become: {str(become).lower()}\n  tasks:\n"
    return head + "".join(f"    - {task}\n" for task in tasks)


TOUCH = f"ansible.builtin.copy: {{content: x, dest: {FILE}, mode: '0644'}}"
REMOVE = f"ansible.builtin.file: {{path: {FILE}, state: absent}}"
# name, playbook, arguments, succeeds, finding in the output or None, text in the output
CASES = [
    ("connect", book("admin:reader", "ansible.builtin.ping: {}"), [], True, None, "ok="),
    ("facts", book("admin:reader", "ansible.builtin.setup: {}"), [], True, None, "ok="),
    ("become works", book("admin", "ansible.builtin.command: id", become=True), [], True, None, ""),
    (
        "become denied",
        book("reader", "ansible.builtin.command: id", become=True),
        [],
        False,
        "Privilege escalation failure",
        "",
    ),
    (
        "undefined variable",
        book("admin", 'ansible.builtin.debug: {msg: "{{ app_port }}"}'),
        [],
        False,
        "Undefined variable",
        "",
    ),
    (
        "undefined attribute",
        book("admin", 'ansible.builtin.debug: {msg: "{{ ansible_play_batch.port }}"}'),
        [],
        False,
        "Undefined variable",
        "",
    ),
    (
        "invalid module",
        book("admin", "no.such.module: {}"),
        [],
        False,
        "Invalid module or missing collection",
        "",
    ),
    (
        "wrong module argument",
        book("admin", "ansible.builtin.copy: {destination: /tmp/x}"),
        [],
        False,
        "Failed task",
        "",
    ),
    (
        "failed command",
        book("admin", "ansible.builtin.command: /bin/false"),
        [],
        False,
        "Failed task",
        "",
    ),
    (
        "missing service",
        book("admin", "ansible.builtin.service: {name: no-such, state: started}", become=True),
        [],
        False,
        "Failed task",
        "",
    ),
    (
        "unreachable",
        book("gone", "ansible.builtin.ping: {}"),
        [],
        False,
        "Failed task",
        "UNREACHABLE",
    ),
    ("first run changes", book("admin", TOUCH), [], True, None, "changed=1"),
    ("second run is idempotent", book("admin", TOUCH), [], True, None, "changed=0"),
    (
        "check mode changes nothing",
        book("admin", REMOVE),
        ["--check", "--diff"],
        True,
        None,
        "changed=1",
    ),
    ("still there after check mode", book("admin", TOUCH), [], True, None, "changed=0"),
    ("removed", book("admin", REMOVE), [], True, None, "changed=1"),
]


def main(argv: list[str]) -> int:
    inventory = argv[0]
    problems = []
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "play.yml"
        for name, text, extra, succeeds, finding, expected in CASES:
            path.write_text(text, encoding="utf-8")
            result = subprocess.run(  # noqa: S603
                [*UVX, "ansible-playbook", "-i", inventory, *extra, str(path)],
                stdin=subprocess.DEVNULL,
                capture_output=True,
                text=True,
                timeout=300,
                check=False,
            )
            output = result.stdout + result.stderr
            found = classify(GUIDE, output)
            right = (finding in found) if finding else not (set(found) - {"Destructive task"})
            if (result.returncode == 0) != succeeds or not right or expected not in output:
                lines = [x for x in output.splitlines() if "fatal" in x or "ERROR" in x][:3]
                problems.append(f"{name}: rc={result.returncode}, found {found}: {lines}")
    print("\n".join(problems) or f"ansible-core: {len(CASES)} runs over SSH as expected.")
    return bool(problems)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
