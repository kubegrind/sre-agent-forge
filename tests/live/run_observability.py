"""Live test: the official Prometheus and Grafana MCP servers against real Prometheus and Grafana.

  python tests/live/run_observability.py

Needs Docker. Everything runs on one throwaway network and is removed afterwards. The service under
test is invented, and its metrics are scraped for real. No Kubernetes metrics are involved.
"""

from __future__ import annotations

import os
import subprocess
import sys
import tempfile
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
LIVE = ROOT / "tests/live/observability"
RUN = f"sre-live-{uuid.uuid4().hex[:8]}"
PROMETHEUS = (
    "prom/prometheus@sha256:e04987641b57704f408e31f6373ba4138ecf27cb4a165d24aabb6c38fddd0f06"
)
GRAFANA = "grafana/grafana@sha256:81556409ba48b2b922e0adb69a2511337d8ba7578f11962eefa6149a2d815101"
NODE = "prom/node-exporter@sha256:7296504d4ada44b7d7ab4431e27e9f9900d8488f8d55842f4b12ae2704e16dfe"
# bcrypt of the example password in tests/live/observability/password
HASH = "$2b$08$hAEjo90yCkI5NaKv.kXSE.l865KPyPztivDstF0BIEYYbCzd9Zli6"


def docker(*args: str, check: bool = True) -> str:
    result = subprocess.run(  # noqa: S603
        ["docker", *args],  # noqa: S607
        capture_output=True,
        encoding="utf-8",
        timeout=600,
        check=False,
    )
    if check and result.returncode:
        raise SystemExit(f"docker {args[0]} failed: {result.stderr[-400:]}")
    return result.stdout


def bind(source: Path, target: str) -> list[str]:
    return ["--mount", f"type=bind,source={source},target={target},readonly"]


def main() -> int:
    docker("build", "--quiet", "--tag", "sre-live-client", str(ROOT / "tests/live/client"))
    names = {name: f"{RUN}-{name}" for name in ("prometheus", "grafana", "node", "app", "client")}
    status = 0
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as temporary:
        web = Path(temporary) / "web.yml"
        web.write_text(f'basic_auth_users: {{reader: "{HASH}"}}\n', encoding="utf-8")
        Path(temporary).chmod(0o755)
        try:
            docker("network", "create", RUN)

            def start(
                name: str, image: str, *command: str, options: list[str] | None = None
            ) -> None:
                docker(
                    *("run", "-d", "--name", names[name], "--network", RUN),
                    *("--network-alias", name, *(options or []), image, *command),
                )

            repo = bind(ROOT, "/repo")
            start(
                "app",
                "sre-live-client",
                "python",
                f"/repo/{LIVE.relative_to(ROOT).as_posix()}/app.py",
                options=repo,
            )
            start("node", NODE)
            # Lifecycle and admin APIs are on, so that a write tool would work if it were exposed.
            start(
                "prometheus",
                PROMETHEUS,
                "--config.file=/etc/prometheus/prometheus.yml",
                "--web.config.file=/web/web.yml",
                "--web.enable-lifecycle",
                "--web.enable-admin-api",
                options=bind(LIVE, "/etc/prometheus") + bind(Path(temporary), "/web"),
            )
            start(
                "grafana",
                GRAFANA,
                options=[
                    *bind(LIVE / "grafana", "/etc/grafana/provisioning"),
                    *(
                        "-e",
                        "GF_SECURITY_ADMIN_PASSWORD",
                        "-e",
                        "GF_ANALYTICS_REPORTING_ENABLED=false",
                    ),
                    *("-e", "GF_ANALYTICS_CHECK_FOR_UPDATES=false"),
                ],
            )
            start("client", "sre-live-client", "sleep", "900", options=repo)
            for phase, stop in (("up", ""), ("prometheus-down", "prometheus"), ("down", "grafana")):
                if stop:
                    docker("stop", "-t", "2", names[stop])
                check = ["docker", "exec", "-e", "GF_SECURITY_ADMIN_PASSWORD", names["client"]]
                check += ["python", "/repo/tests/live/check_observability.py", phase]
                status |= subprocess.run(check, timeout=600, check=False).returncode  # noqa: S603
                if phase == "up":
                    running = docker("inspect", "-f", "{{.State.Running}}", names["prometheus"])
                    if running.strip() != "true":
                        print("Prometheus was stopped by a tool")
                        status = 1
        finally:
            docker("rm", "-f", "-v", *names.values(), check=False)
            docker("network", "rm", RUN, check=False)
    return status


if __name__ == "__main__":
    os.environ["GF_SECURITY_ADMIN_PASSWORD"] = uuid.uuid4().hex
    sys.exit(main())
