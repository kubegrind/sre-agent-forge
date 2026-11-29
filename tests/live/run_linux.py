"""Live test: linux-mcp against a real host, in throwaway containers, then real ansible-core.

  python tests/live/run_linux.py

Needs Docker. It creates one network and two containers, uses a key made for this run, never reads
your SSH configuration, and removes what it created. The host container is privileged, because it
runs systemd, and is reachable only on its own network.
"""

from __future__ import annotations

import subprocess
import sys
import time
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
RUN = f"sre-live-{uuid.uuid4().hex[:8]}"
# nokey is allowed by the policy but its host key is not known; other is not in the policy.
ALIASES = ("host.example.com", "nokey.example.com", "other.internal")


def docker(*args: str, check: bool = True, text: str | None = None) -> str:
    result = subprocess.run(  # noqa: S603
        ["docker", *args],  # noqa: S607
        input=text,
        capture_output=True,
        encoding="utf-8",
        timeout=600,
        check=False,
    )
    if check and result.returncode:
        raise SystemExit(f"docker {args[0]} failed: {result.stderr[-400:]}")
    return result.stdout


def main() -> int:
    live = ROOT / "tests/live"
    for name in ("linux", "client"):
        docker("build", "--quiet", "--tag", f"sre-live-{name}", str(live / name))
    host, client = f"{RUN}-host", f"{RUN}-client"
    try:
        docker("network", "create", RUN)
        aliases = [part for alias in ALIASES for part in ("--network-alias", alias)]
        options = ["--privileged", "--cgroupns=private", "--tmpfs", "/run", "--tmpfs", "/run/lock"]
        # A real filesystem that the test fills completely.
        options += ["--tmpfs", "/full:size=1m"]
        docker("run", "-d", "--name", host, "--network", RUN, *aliases, *options, "sre-live-linux")
        mount = f"type=bind,source={ROOT},target=/repo,readonly"
        docker(
            *("run", "-d", "--name", client, "--network", RUN, "--mount", mount),
            *("--cap-drop", "ALL", "--security-opt", "no-new-privileges"),
            *("sre-live-client", "sleep", "900"),
        )
        for _ in range(60):
            state = docker("exec", host, "systemctl", "is-active", "ssh", check=False)
            failed = docker("exec", host, "systemctl", "is-failed", "broken", check=False)
            if state.strip() == "active" and failed.strip() == "failed":
                break
            time.sleep(1)
        else:
            raise SystemExit("the test host did not start")
        docker("exec", host, "sh", "-c", "head -c 2m /dev/zero > /full/data || true", check=False)

        keygen = "mkdir -m 700 -p ~/.ssh && ssh-keygen -q -t ed25519 -N '' -f ~/.ssh/id_ed25519"
        docker("exec", client, "sh", "-c", keygen)
        public = docker("exec", client, "sh", "-c", "cat ~/.ssh/id_ed25519.pub")
        home = "/home/sre-readonly/.ssh/authorized_keys"
        docker("exec", "-i", "-u", "sre-readonly", host, "sh", "-c", f"cat > {home}", text=public)
        host_key = docker("exec", host, "cat", "/etc/ssh/ssh_host_ed25519_key.pub").split()[:2]
        known = "".join(f"{alias} {' '.join(host_key)}\n" for alias in (ALIASES[0], ALIASES[2]))
        docker("exec", "-i", client, "sh", "-c", "cat > ~/.ssh/known_hosts", text=known)

        before = docker("exec", host, "sh", "-c", FINGERPRINT)
        status = 0
        for script in ("check_linux.py", "check_ansible.py"):
            result = subprocess.run(  # noqa: S603
                ["docker", "exec", client, "python", f"/repo/tests/live/{script}"],  # noqa: S607
                timeout=600,
                check=False,
            )
            status |= result.returncode
        if docker("exec", host, "sh", "-c", FINGERPRINT) != before:
            print("the host changed during the test")
            status = 1
        return status
    finally:
        docker("rm", "-f", host, client, check=False)
        docker("network", "rm", RUN, check=False)


# Files, accounts and unit states that a read-only tool must leave alone.
FINGERPRINT = (
    "find /etc /home /usr /opt /root /full -xdev -type f -printf '%p %s %T@ %m %u\\n' "
    "| sort | sha256sum; systemctl list-unit-files --no-legend | sha256sum; "
    "systemctl is-active ssh broken canary"
)

if __name__ == "__main__":
    sys.exit(main())
