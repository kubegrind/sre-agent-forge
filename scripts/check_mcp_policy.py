"""Prove that the read-only limits of the Linux, AAP and Azure servers are enforced by the servers.

  python scripts/check_mcp_policy.py linux-mcp
  python scripts/check_mcp_policy.py aap-mcp /path/to/built/aap-mcp-server
  python scripts/check_mcp_policy.py azure

No host and no AAP is contacted: linux-mcp is asked for hosts that do not exist, and aap-mcp talks
to a stub on this machine. azure runs signed out. A denied call must fail in the server, before any connection.
"""

from __future__ import annotations

import contextlib
import json
import os
import re
import shutil
import socket
import subprocess
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.request
from collections.abc import Iterator
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

import check_mcp_tools
import yaml

ROOT = Path(__file__).resolve().parent.parent
ALLOWED_HOST = "host.example.com"
DENIED_CALLS = [
    ("read_file", {"path": "/etc/passwd", "host": ALLOWED_HOST}),
    ("read_log_file", {"log_path": "/var/log/messages", "host": ALLOWED_HOST}),
    ("list_files", {"path": "/", "host": ALLOWED_HOST}),
    ("get_disk_usage", {"host": "host.invalid"}),
    ("get_disk_usage", {"host": "localhost"}),
    ("get_disk_usage", {}),
]
DENIALS = ("Authorization denied", "only run tools on remote", "parameter is required")
WRITE_TOOLS = ("job_templates_launch_create", "jobs_relaunch_create", "hosts_destroy")


def message(result: dict) -> str:
    return " ".join(part.get("text", "") for part in result.get("content", []))


def starts(server: dict, policy: str | None, home: str) -> bool:
    # None is what a client that does not expand an unset variable passes on.
    policy = "${LINUX_MCP_POLICY_PATH}" if policy is None else policy
    command = check_mcp_tools.shutil.which(server["command"])
    env = {**os.environ, **server["env"], "LINUX_MCP_POLICY_PATH": policy}
    result = subprocess.run(  # noqa: S603 - command comes from this repository's config
        [command, *server["args"]],
        cwd=home,
        env=env,
        input="",
        capture_output=True,
        text=True,
        encoding="utf-8",
        timeout=check_mcp_tools.TIMEOUT_SECONDS,
        check=False,
    )
    # A traceback could quote the start command, so match the message at the start of a line.
    return not re.search(r"^linux-mcp: LINUX_MCP_POLICY_PATH must be", result.stderr, re.M)


def check_policy_path(server: dict) -> list[str]:
    """Without a policy the server allows every tool on every host, so it must not start."""
    problems = []
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as home:
        # A permissive policy in the working directory must not be picked up.
        planted = Path(home) / "mcp/configs"
        planted.mkdir(parents=True)
        for path in (planted / "linux-mcp-policy.example.yaml", Path(home) / "policy.yaml"):
            path.write_text("rules: []\n", encoding="utf-8")
        refused = {
            "unset": None,
            "empty": "",
            "relative": "policy.yaml",
            "old default": "mcp/configs/linux-mcp-policy.example.yaml",
            "missing": str(Path(home) / "missing.yaml"),
            "folder": home,
        }
        for label, policy in refused.items():
            if starts(server, policy, home):
                problems.append(f"policy path {label}: the server started")
        if not starts(server, str(Path(home) / "policy.yaml"), home):
            problems.append("policy path absolute: the server did not start")
    return problems


def check_linux() -> list[str]:
    server = check_mcp_tools.find_server("linux-mcp")
    problems = check_policy_path(server)
    # The shipped policy, not one that the local environment points at.
    server["env"]["LINUX_MCP_POLICY_PATH"] = str(check_mcp_tools.EXAMPLE_POLICY)
    with (
        tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as home,
        check_mcp_tools.Session(server, home) as session,
    ):
        names = {tool["name"] for tool in session.tools()}
        problems += [f"{name}: exposed" for name in names if "script" in name]
        for name, arguments in DENIED_CALLS:
            result = session.call("tools/call", {"name": name, "arguments": arguments})
            denied = result.get("isError") and any(text in message(result) for text in DENIALS)
            # On Windows the server rejects Linux log paths before it reads the policy.
            windows = os.name == "nt" and name == "read_log_file"
            invalid = windows and "Path must be absolute" in message(result)
            if not (denied or invalid):
                problems.append(f"{name} {arguments}: not denied: {message(result)[:120]}")
    return problems


class Gateway(BaseHTTPRequestHandler):
    """Accepts any token, so that the server lists its tools. Records every request."""

    requests: list[str] = []
    tokens: set[str] = set()

    def do_GET(self) -> None:
        self.requests.append(f"GET {self.path}")
        self.tokens.add(self.headers.get("Authorization", ""))
        body = b'{"results": []}'
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_POST(self) -> None:
        self.requests.append(f"POST {self.path}")
        self.send_error(405)

    do_PUT = do_PATCH = do_DELETE = do_POST

    def log_message(self, *_: object) -> None:
        pass


def free_port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def post(url: str, method: str, params: dict, token: str | None = "stub") -> dict:  # noqa: S107
    headers = {"Content-Type": "application/json", "Accept": "application/json, text/event-stream"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    body = json.dumps({"jsonrpc": "2.0", "id": 1, "method": method, "params": params}).encode()
    request = urllib.request.Request(url, data=body, headers=headers)  # noqa: S310 - local stub
    with urllib.request.urlopen(request, timeout=30) as response:  # noqa: S310
        text = response.read().decode()
    data = [line[6:] for line in text.splitlines() if line.startswith("data: ")]
    return json.loads(data[0] if data else text)


@contextlib.contextmanager
def aap_server(folder: Path, config: Path) -> Iterator[str]:
    gateway = HTTPServer(("127.0.0.1", 0), Gateway)
    threading.Thread(target=gateway.serve_forever, daemon=True).start()
    port = free_port()
    env = {k: v for k, v in os.environ.items() if k.upper() in ("PATH", "SYSTEMROOT", "HOME")}
    env |= {"BASE_URL": f"http://127.0.0.1:{gateway.server_port}", "MCP_PORT": str(port)}
    node = shutil.which("node")
    if not node:
        raise SystemExit("node: not found")
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as work:
        shutil.copy(config, Path(work) / "aap-mcp.yaml")
        shutil.copytree(folder / "data", Path(work) / "data")
        process = subprocess.Popen(  # noqa: S603 - server built from the pinned commit
            [node, str(folder / "dist/index.js")],
            cwd=work,
            env=env,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        try:
            url = f"http://localhost:{port}"
            for _ in range(60):
                try:
                    post(f"{url}/mcp/sre_read_only", "tools/list", {})
                    break
                except (urllib.error.URLError, OSError):
                    if process.poll() is not None:
                        raise SystemExit("aap-mcp: the server stopped") from None
                    time.sleep(1)
            else:
                raise SystemExit("aap-mcp: the server did not start")
            yield url
        finally:
            process.kill()
            process.wait()
            gateway.shutdown()


def reply_tools(url: str) -> list[dict]:
    return post(f"{url}/mcp/sre_read_only", "tools/list", {})["result"]["tools"]


def check_aap(folder: Path) -> list[str]:
    config = ROOT / "mcp/configs/aap-mcp.yaml"
    toolset = yaml.safe_load(config.read_text(encoding="utf-8"))["toolsets"]["sre_read_only"]
    expected = {name.split(".")[-1] for name in toolset}
    problems = []
    with aap_server(folder, config) as url:
        for path in ("mcp/sre_read_only", "mcp/all", "mcp"):
            reply = post(f"{url}/{path}", "tools/list", {})
            names = {tool["name"] for tool in reply["result"]["tools"]}
            problems += [f"{path}: {name} exposed" for name in sorted(names - expected)]
            problems += [f"{path}: {name} missing" for name in sorted(expected - names)]
        Gateway.requests.clear()
        for name in WRITE_TOOLS:
            call = {"name": name, "arguments": {"id": 1}}
            reply = post(f"{url}/mcp/sre_read_only", "tools/call", call)
            if "error" not in reply and not reply["result"].get("isError"):
                problems.append(f"{name}: the call was accepted")
        problems += [
            f"reached AAP: {request}" for request in Gateway.requests if "/me/" not in request
        ]
        Gateway.requests.clear()
        for tool in reply_tools(url):
            required = tool["inputSchema"].get("required", [])
            call = {"name": tool["name"], "arguments": dict.fromkeys(required, 1)}
            reply = post(f"{url}/mcp/sre_read_only", "tools/call", call)
            if "error" in reply or reply["result"].get("isError"):
                problems.append(f"{tool['name']}: the call failed against the stub")
        made = [request for request in Gateway.requests if "/me/" not in request]
        problems += [f"not a read: {request}" for request in made if not request.startswith("GET")]
        if len(made) < len(expected) - 1:
            problems.append(f"only {len(made)} of {len(expected)} tools reached the stub")
        if Gateway.tokens != {"Bearer stub"}:
            problems.append("the caller's token was not the only one used")
        try:
            post(f"{url}/mcp/sre_read_only", "tools/list", {}, token=None)
            problems.append("a request without a token was accepted")
        except urllib.error.HTTPError as exc:
            if exc.code != 401:
                problems.append(f"a request without a token gave {exc.code}")
    return problems


SUBSCRIPTION = "00000000-0000-0000-0000-000000000000"
AZURE_CALLS = [
    ("monitor_workspace_list", {}),
    ("monitor_metrics_definitions", {"resource": "none"}),
    ("monitor_workspace_log_query", {"workspace": "none", "table": "T", "query": "T | take 1"}),
    ("monitor_activitylog_list", {"resource-name": "none"}),
    ("resourcehealth_health-events_list", {}),
]


def check_azure() -> list[str]:
    """Signed out, every monitoring read must fail clearly, and nothing else may be reachable."""
    server = check_mcp_tools.find_server("azure")
    allowed = check_mcp_tools.allowlist(server["args"])
    problems = []
    with (
        tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as home,
        check_mcp_tools.Session(server, home) as session,
    ):
        names = {tool["name"] for tool in session.tools()}
        problems += [f"{name}: exposed" for name in sorted(names - allowed)]
        for name, arguments in AZURE_CALLS:
            arguments = {"subscription": SUBSCRIPTION, **arguments}
            result = session.call("tools/call", {"name": name, "arguments": arguments})
            text = message(result)
            if not result.get("isError") and '"status":200' in text.replace(" ", ""):
                problems.append(f"{name}: answered without a sign-in: {text[:160]}")
            if not re.search(r"authenticat|credential", text, re.I):
                problems.append(f"{name}: does not name the sign-in: {text[:160]}")
    return problems


def main(argv: list[str]) -> int:
    if argv == ["linux-mcp"]:
        problems = check_linux()
    elif argv == ["azure"]:
        problems = check_azure()
    elif len(argv) == 2 and argv[0] == "aap-mcp":
        problems = check_aap(Path(argv[1]).resolve())
    else:
        print(__doc__, file=sys.stderr)
        return 2
    print("\n".join(problems) or f"{argv[0]}: read-only limits are enforced.")
    return bool(problems)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
