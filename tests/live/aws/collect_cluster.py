"""Read a throwaway cluster through kubernetes-mcp with a read-only kubeconfig, into one file.

python tests/live/aws/collect_cluster.py OUTPUT.json READER_KUBECONFIG NAMESPACE [NAMESPACE ...]
"""

from __future__ import annotations

import json
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "scripts"))

import check_mcp_tools  # noqa: E402


def main(argv: list[str]) -> int:
    output, kubeconfig, *namespaces = argv
    results: dict[str, dict] = {}
    try:
        read(kubeconfig, namespaces, results)
    finally:
        # Keep what was read if a later call fails.
        Path(output).write_text(json.dumps(results, indent=1), encoding="utf-8")
    return 0


def read(kubeconfig: str, namespaces: list[str], results: dict[str, dict]) -> None:
    server = check_mcp_tools.find_server("kubernetes-mcp")
    server["env"] = {}
    with (
        tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as home,
        check_mcp_tools.Session(server, home, {"KUBECONFIG": kubeconfig}) as session,
    ):

        def call(name: str, **arguments: object) -> dict:
            result = session.call("tools/call", {"name": name, "arguments": arguments})
            text = " ".join(part.get("text", "") for part in result.get("content", []))
            key = " ".join([name, *map(str, arguments.values())])
            results[key] = {"error": bool(result.get("isError")), "text": text}
            return results[key]

        call("list_namespaces")
        call("get_node_health")
        call("get_resource_usage")
        for namespace in namespaces:
            call("get_resource_usage", namespace=namespace)
            pods = json.loads(call("list_pods", namespace=namespace)["text"])
            for pod in pods.get("items") or pods.get("pods") or []:
                name = pod["name"]
                call("describe_pod", namespace=namespace, pod_name=name)
                call("get_pod_events", namespace=namespace, pod_name=name)
                for previous in (False, True):
                    call("get_pod_logs", namespace=namespace, pod_name=name, previous=previous)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
