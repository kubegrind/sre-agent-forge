"""Runs inside the client container of run_linux.py: real ansible-core output against the signals.

The playbooks only touch a temporary folder of the container.
"""

from __future__ import annotations

import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, "/repo/scripts")

from signals import classify  # noqa: E402

GUIDE = ".claude/agents/ansible-automation-engineer.md"
ANSIBLE = [
    *("uvx", "-q", "--python", "3.13", "--exclude-newer", "2026-11-28T00:00:00Z"),
    *("--from", "ansible-core==2.22.0", "ansible-playbook", "-i", "localhost,", "-c", "local"),
]
HEAD = "- hosts: all\n  gather_facts: false\n  tasks:\n"
CASES = [
    (
        "undefined variable",
        HEAD + '    - ansible.builtin.debug:\n        msg: "{{ app_port }}"\n',
        "Undefined variable",
    ),
    (
        "invalid module",
        HEAD + "    - name: Unknown\n      no.such.module: {}\n",
        "Invalid module or missing collection",
    ),
    ("failed task", HEAD + "    - ansible.builtin.command: /bin/false\n", "Failed task"),
]


def play(playbook: Path) -> tuple[int, str]:
    result = subprocess.run(  # noqa: S603
        [*ANSIBLE, str(playbook)],
        stdin=subprocess.DEVNULL,
        capture_output=True,
        text=True,
        timeout=300,
        check=False,
    )
    return result.returncode, result.stdout + result.stderr


def main() -> int:
    problems = []
    with tempfile.TemporaryDirectory() as temporary:
        folder = Path(temporary)
        book = folder / "play.yml"
        for name, text, cause in CASES:
            book.write_text(text, encoding="utf-8")
            code, output = play(book)
            # ansible-core quotes the failing task, which can match other signals as well.
            if not code or cause not in classify(GUIDE, output):
                found = classify(GUIDE, output)
                problems.append(f"{name}: expected {cause!r}, found {found}: {output[-300:]}")
        append = f"    - ansible.builtin.shell: echo x >> {folder / 'file'}\n"
        book.write_text(HEAD + append, encoding="utf-8")
        play(book)
        if "changed=1" not in play(book)[1]:
            problems.append("the non-idempotent play did not change on its second run")
        if "Possibly not idempotent" not in classify(GUIDE, book.read_text(encoding="utf-8")):
            problems.append("the non-idempotent play is not classified")
        book.write_text(
            HEAD + "    - ansible.builtin.debug:\n        msg: fine\n", encoding="utf-8"
        )
        code, output = play(book)
        if code or classify(GUIDE, output):
            problems.append(f"a healthy run is classified: {classify(GUIDE, output)}")
    print("\n".join(problems) or f"ansible-core: {len(CASES) + 2} real runs match the signals.")
    return bool(problems)


if __name__ == "__main__":
    sys.exit(main())
