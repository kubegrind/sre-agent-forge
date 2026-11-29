"""Live test: kubernetes-mcp against a real, throwaway kind cluster, with its least-privilege RBAC.

  python tests/live/run_kubernetes.py /path/to/kind

Needs Docker, kubectl and uv. It uses its own kubeconfig, never the one you have, and deletes the
cluster afterwards. There is no GPU: only the scheduler's reaction to a GPU request is real.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import time
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import check_mcp_tools  # noqa: E402
from signals import classify  # noqa: E402

GUIDE = "skills/gpu-kubernetes-troubleshooting/SKILL.md"
NODE = (
    "kindest/node:v1.37.0@sha256:a1ed56cfb0e7b93589bdf97c8cd566405a265939e3620fc4f5de89adff580ae5"
)
ACCOUNT = "system:serviceaccount:kubernetes-mcp:kubernetes-mcp"
FORBIDDEN = [
    ("get", "secrets"),
    ("list", "secrets"),
    ("get", "configmaps"),
    ("create", "pods"),
    ("delete", "pods"),
    ("create", "pods/exec"),
    ("patch", "deployments.apps"),
    ("update", "nodes"),
]
READS = [
    ("list_namespaces", {}, "live"),
    ("list_pods", {"namespace": "live"}, "needs-gpu"),
    ("describe_pod", {"namespace": "live", "pod_name": "crash"}, "crash"),
    ("get_deployment_status", {"namespace": "live", "deployment_name": "web"}, "web"),
    ("get_rollout_status", {"namespace": "live", "deployment_name": "web"}, "web"),
    ("get_service_endpoints", {"namespace": "live", "service_name": "web"}, "8080"),
    ("get_node_health", {}, "Ready"),
]


class Cluster:
    def __init__(self, kind: str, folder: Path) -> None:
        self.kind, self.name = kind, f"sre-live-{uuid.uuid4().hex[:8]}"
        self.admin, self.reader = folder / "admin.yaml", folder / "reader.yaml"
        # Nothing here may fall back to the user's own cluster.
        self.env = {**os.environ, "KUBECONFIG": str(self.admin)}

    def run(self, *args: str, text: str | None = None, check: bool = True) -> str:
        result = subprocess.run(  # noqa: S603
            args,
            input=text,
            capture_output=True,
            encoding="utf-8",
            env=self.env,
            timeout=600,
            check=False,
        )
        if check and result.returncode:
            raise SystemExit(f"{' '.join(args[:3])} failed: {result.stderr[-400:]}")
        return result.stdout

    def kubectl(self, *args: str, **options: object) -> str:
        return self.run("kubectl", "--kubeconfig", str(self.admin), *args, **options)

    def __enter__(self) -> Cluster:
        try:
            self.run(
                *(self.kind, "create", "cluster", "--name", self.name, "--image", NODE),
                *("--kubeconfig", str(self.admin), "--wait", "180s"),
            )
            rbac = ROOT / "mcp/custom/kubernetes-mcp/deploy/rbac.yaml"
            self.kubectl("apply", "-f", str(rbac))
            self.kubectl("create", "namespace", "live")
            # Pods are refused until the controller has made the namespace's default account.
            for _ in range(60):
                if self.kubectl("get", "sa", "default", "-n", "live", "-o", "name", check=False):
                    break
                time.sleep(1)
            self.kubectl("apply", "-f", str(ROOT / "tests/live/kubernetes/workloads.yaml"))
            self.kubectl(
                "wait",
                "-n",
                "live",
                "--for=condition=Available",
                "deployment/web",
                "--timeout=240s",
            )
            self._reader()
        except BaseException:
            self.__exit__()
            raise
        return self

    def __exit__(self, *_: object) -> None:
        self.run(
            *(self.kind, "delete", "cluster", "--name", self.name),
            *("--kubeconfig", str(self.admin)),
            check=False,
        )

    def _reader(self) -> None:
        """A kubeconfig that holds only a short-lived token of the read-only account."""
        account = ("kubernetes-mcp", "-n", "kubernetes-mcp")
        token = self.kubectl("create", "token", *account, "--duration", "30m").strip()
        config = json.loads(self.kubectl("config", "view", "--raw", "-o", "json"))
        config["users"] = [{"name": "reader", "user": {"token": token}}]
        config["contexts"][0]["context"]["user"] = "reader"
        self.reader.write_text(json.dumps(config), encoding="utf-8")


def check(cluster: Cluster) -> list[str]:
    problems = []
    for verb, resource in FORBIDDEN:
        answer = cluster.kubectl(
            "auth", "can-i", verb, resource, "--as", ACCOUNT, "-n", "live", check=False
        )
        if answer.strip() != "no":
            problems.append(f"RBAC allows {verb} {resource}")

    server = check_mcp_tools.find_server("kubernetes-mcp")
    server["env"] = {}
    with (
        tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as home,
        check_mcp_tools.Session(server, home, {"KUBECONFIG": str(cluster.reader)}) as session,
    ):

        def call(name: str, arguments: dict) -> tuple[bool, str]:
            result = session.call("tools/call", {"name": name, "arguments": arguments})
            text = " ".join(part.get("text", "") for part in result.get("content", []))
            return not result.get("isError"), text

        everything = ""
        for name, arguments, expected in READS:
            ok, text = call(name, arguments)
            everything += text
            if not ok or expected not in text:
                problems.append(f"{name}: failed on a real cluster: {text[:200]}")

        wanted = "GPU scheduling failure"
        for _ in range(30):
            _, text = call("get_pod_events", {"namespace": "live", "pod_name": "needs-gpu"})
            if wanted in classify(GUIDE, text):
                break
            time.sleep(2)
        else:
            problems.append(f"a real GPU scheduling event is not classified: {text[:200]}")
        everything += text
        ok, text = call("get_pod_events", {"namespace": "live", "pod_name": "web"})
        if classify(GUIDE, text):
            problems.append("events of a healthy workload are classified as a GPU problem")

        for previous in (False, True):
            arguments = {"namespace": "live", "pod_name": "crash", "previous": previous}
            for _ in range(30):
                ok, text = call("get_pod_logs", arguments)
                # The kubelet may delete the previous container at any time, and then must be reported.
                gone = previous and '"log_deleted": true' in text and '"logs": ""' in text
                if ok and ("password" in text or gone):
                    break
                time.sleep(2)
            else:
                problems.append(f"get_pod_logs previous={previous}: no log line: {text[:160]}")
            everything += text
        if "EXAMPLE-CANARY-VALUE" in everything:
            problems.append("a secret value reached the tool output")
    return problems


def main(argv: list[str]) -> int:
    if len(argv) != 1:
        print(__doc__, file=sys.stderr)
        return 2
    with (
        tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder,
        Cluster(argv[0], Path(folder)) as cluster,
    ):
        problems = check(cluster)
    summary = f"kubernetes-mcp: {len(READS) + 4} reads and {len(FORBIDDEN)} RBAC denials on a real cluster."
    print("\n".join(problems) or summary)
    return bool(problems)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
