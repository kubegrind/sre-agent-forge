"""Live test: docker-mcp and the Docker skills against a real engine, with containers that fail.

  python tests/live/run_docker.py

Needs Docker with Compose v2, and uv. It creates one network, one Compose project and labelled
containers that crash, run out of memory, fail health checks, are throttled, fill a tmpfs, fail DNS
and connections, and run with risky settings. It starts the read-only socket proxy from
mcp/custom/docker-mcp/deploy, runs tests/live/check_docker.py against it, and removes everything it
created, also on failure. One test container mounts the Docker socket read-only to give the
security skill a real example; it only sleeps.
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import tempfile
import time
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
SERVER = ROOT / "mcp/custom/docker-mcp"
PROXY_FILE = SERVER / "deploy/socket-proxy.compose.yaml"
RUN = f"sre-live-docker-{uuid.uuid4().hex[:8]}"
LABEL = f"sre-live-docker={RUN}"
BUSYBOX = "busybox:1.37@sha256:a7dbc319b1438115a207e11930dc4bb3e643dcb3ec0bdd694bb36cd8fad289ec"
MISSING_IMAGE = "sre-agent-forge-live/does-not-exist:0.0.0"
COMPOSE = f"""
name: {RUN}
services:
  db:
    image: {BUSYBOX}
    command: ["sleep", "600"]
    labels: ["{LABEL}"]
    healthcheck:
      test: ["CMD", "false"]
      interval: 1s
      timeout: 1s
      retries: 2
  app:
    image: {BUSYBOX}
    command: ["sleep", "600"]
    labels: ["{LABEL}"]
    depends_on:
      db:
        condition: service_healthy
"""


def docker(*args: str, check: bool = True, timeout: int = 300) -> subprocess.CompletedProcess:
    result = subprocess.run(  # noqa: S603
        ["docker", *args],  # noqa: S607
        capture_output=True,
        encoding="utf-8",
        errors="replace",
        timeout=timeout,
        check=False,
        env={**os.environ, "MSYS_NO_PATHCONV": "1"},
    )
    if check and result.returncode:
        raise SystemExit(f"docker {' '.join(args[:2])} failed: {result.stderr[-400:]}")
    return result


def run(name: str, *options: str, command: list[str]) -> None:
    docker("run", "-d", "--name", f"{RUN}-{name}", "--label", LABEL, *options, BUSYBOX, *command)


def proxy_settings() -> tuple[str, str]:
    text = PROXY_FILE.read_text(encoding="utf-8")
    image = re.search(r"image: (\S+)", text)[1]
    rule = re.search(r'"-allowGET=(.+)"', text)[1].replace("\\\\", "\\")
    return image, rule


def socket_group() -> str:
    found = docker(
        "run", "--rm", "-v", "/var/run/docker.sock:/s:ro", BUSYBOX, "stat", "-c", "%g", "/s"
    )
    return found.stdout.strip()


def create_oom(attempts: int = 3) -> int:
    """A container killed at its memory limit. Returns the attempts until the engine flagged it.

    On GitHub's Ubuntu runners the engine sometimes reports exit 137 without OOMKilled and without
    an oom event, on the same image where other runs flag it. Returns 0 if it never did.
    """
    name = f"{RUN}-oom"
    for attempt in range(1, attempts + 1):
        if attempt > 1:
            docker("rm", "-f", name)
        run("oom", "-m", "16m", "--memory-swap", "16m", command=["tail", "/dev/zero"])
        docker("wait", name, timeout=60)
        if docker("inspect", "--format", "{{.State.OOMKilled}}", name).stdout.strip() == "true":
            return attempt
    return 0


def create_failures(evidence: dict[str, str]) -> None:
    sh = ["sh", "-c"]
    run(
        "crash",
        "--restart",
        "always",
        command=[*sh, "echo starting; echo password=hunter2-live; exit 3"],
    )
    evidence["oom-attempts"] = str(create_oom())
    run(
        "sick",
        *("--health-cmd", "false", "--health-interval", "1s", "--health-retries", "2"),
        command=["sleep", "600"],
    )
    run("cpu", "--cpus", "0.1", command=[*sh, "while :; do :; done"])
    run(
        "disk",
        "--tmpfs",
        "/full:size=1m",
        command=[*sh, "dd if=/dev/zero of=/full/f bs=64k count=64; sleep 600"],
    )
    run("target", "--network", RUN, "--network-alias", "target", command=["sleep", "600"])
    # On the default bridge, other containers cannot be resolved by name.
    run(
        "dns", command=[*sh, "while :; do wget -q -T 2 -O- http://target:8080/ 2>&1; sleep 2; done"]
    )
    # Same network, name resolves, nothing listens.
    run(
        "conn",
        "--network",
        RUN,
        command=[*sh, "while :; do wget -q -T 2 -O- http://target:8080/ 2>&1; sleep 2; done"],
    )
    run(
        "risky",
        *("--privileged", "--cap-add", "SYS_ADMIN", "--pid", "host"),
        *("-v", "/var/run/docker.sock:/var/run/docker.sock:ro", "-e", "API_TOKEN=live-not-real"),
        command=["sleep", "600"],
    )
    pulled = docker("pull", MISSING_IMAGE, check=False, timeout=120)
    evidence["pull"] = pulled.stderr
    with tempfile.TemporaryDirectory() as folder:
        compose = Path(folder) / "compose.yaml"
        compose.write_text(COMPOSE, encoding="utf-8")
        up = docker("compose", "-f", str(compose), "up", "-d", check=False, timeout=180)
        evidence["compose"] = up.stdout + up.stderr


def cli_evidence(evidence: dict[str, str]) -> None:
    """What the Docker CLI prints, as a user would paste it."""
    since = docker("events", "--since", "5m", "--until", "0s", "--filter", f"label={LABEL}")
    evidence["events"] = since.stdout
    evidence["ps"] = docker("ps", "-a", "--filter", f"label={LABEL}").stdout
    for name in ("oom", "crash", "sick"):
        evidence[f"state-{name}"] = docker(
            "inspect", "--format", "{{json .State}}", f"{RUN}-{name}"
        ).stdout
    for name in ("dns", "conn", "disk"):
        evidence[f"logs-{name}"] = (
            docker("logs", "--tail", "5", f"{RUN}-{name}").stdout
            + docker("logs", "--tail", "5", f"{RUN}-{name}").stderr
        )
    evidence["risky"] = docker(
        "inspect",
        "--format",
        "{{json .HostConfig}} {{json .Mounts}} {{json .Config.Env}}",
        f"{RUN}-risky",
    ).stdout


def fingerprint() -> str:
    """Containers, images, networks and volumes. The server must not change any of them."""
    parts = [
        docker("ps", "-aq", "--no-trunc").stdout,
        docker("images", "-q", "--no-trunc").stdout,
        docker("network", "ls", "-q").stdout,
        docker("volume", "ls", "-q").stdout,
    ]
    return "\n".join(" ".join(sorted(part.split())) for part in parts)


def main() -> int:
    if docker("compose", "version", check=False).returncode:
        raise SystemExit("Docker Compose v2 is needed")
    docker("pull", "--quiet", BUSYBOX)
    image, rule = proxy_settings()
    docker("pull", "--quiet", image)
    proxy = f"{RUN}-proxy"
    evidence: dict[str, str] = {}
    try:
        docker("network", "create", "--label", LABEL, RUN)
        docker(
            *("run", "-d", "--name", proxy, "--label", LABEL, "--user", f"65534:{socket_group()}"),
            *("--read-only", "--cap-drop", "ALL", "--security-opt", "no-new-privileges"),
            *("-v", "/var/run/docker.sock:/var/run/docker.sock:ro", "-p", "127.0.0.1::2375"),
            image,
            *(
                "-listenip=0.0.0.0",
                "-allowfrom=0.0.0.0/0",
                "-allowHEAD=/_ping",
                f"-allowGET={rule}",
            ),
        )
        port = docker("port", proxy, "2375/tcp").stdout.split(":")[-1].strip()
        create_failures(evidence)
        time.sleep(15)
        cli_evidence(evidence)
        before = fingerprint()
        with tempfile.TemporaryDirectory() as folder:
            files = Path(folder)
            (files / "evidence.json").write_text(json.dumps(evidence), encoding="utf-8")
            env = {
                **os.environ,
                "LIVE_RUN": RUN,
                # A pull by tag and digest stores no tag, so the image is found by its digest.
                "LIVE_IMAGE": "busybox@" + BUSYBOX.split("@")[1],
                "LIVE_LABEL": LABEL,
                "LIVE_PROXY": f"tcp://127.0.0.1:{port}",
                "LIVE_EVIDENCE": str(files / "evidence.json"),
                "LIVE_AUDIT": str((files / "audit.log").resolve()),
            }
            env.pop("VIRTUAL_ENV", None)
            result = subprocess.run(  # noqa: S603
                [  # noqa: S607
                    "uv",
                    "run",
                    "--directory",
                    str(SERVER),
                    "--locked",
                    "--no-dev",
                    "python",
                    str(ROOT / "tests/live/check_docker.py"),
                ],
                env=env,
                timeout=900,
                check=False,
            )
        status = result.returncode
        if fingerprint() != before:
            print("FAIL the engine changed while docker-mcp was in use")
            status = 1
        return status
    finally:
        cleanup()


def cleanup() -> None:
    with tempfile.TemporaryDirectory() as folder:
        compose = Path(folder) / "compose.yaml"
        compose.write_text(COMPOSE, encoding="utf-8")
        docker("compose", "-f", str(compose), "down", "--timeout", "1", check=False)
    left = docker("ps", "-aq", "--filter", f"label={LABEL}", check=False).stdout.split()
    if left:
        docker("rm", "-f", *left, check=False)
    docker("network", "rm", RUN, check=False)
    remaining = docker("ps", "-aq", "--filter", f"label={LABEL}", check=False).stdout.split()
    networks = docker(
        "network", "ls", "-q", "--filter", f"label={LABEL}", check=False
    ).stdout.split()
    if remaining or networks:
        print(f"WARNING left behind: {remaining + networks}")
    else:
        print("cleanup: every container and network of the run was removed")


if __name__ == "__main__":
    sys.exit(main())
