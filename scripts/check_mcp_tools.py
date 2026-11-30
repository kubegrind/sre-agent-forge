"""Start a configured MCP server without credentials and check the tools that agents rely on.

  python scripts/check_mcp_tools.py azure
  AKS_MCP_PATH=/path/to/aks-mcp python scripts/check_mcp_tools.py aks-mcp

Every tool an agent lists must exist and be marked read-only. If the configuration has a --tool
allowlist, the server must expose exactly those tools. Tools are only listed, never called.
azure-arm cannot be checked this way, because its tools appear only after sign-in.
"""

from __future__ import annotations

import contextlib
import json
import os
import re
import shutil
import signal
import socket
import subprocess
import sys
import tempfile
import threading
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
EXAMPLE_POLICY = ROOT / "mcp/configs/linux-mcp-policy.example.yaml"
# For one request, not for a session.
TIMEOUT_SECONDS = 240
# These servers publish no annotations. The API calls of the named tools were read in the pinned
# version, and only read. A new version needs a new review.
REVIEWED_TOOLS = {
    "cloudwatch": (
        "awslabs.cloudwatch-mcp-server==0.3.2",
        {
            "analyze_log_group",
            "analyze_metric",
            "describe_log_groups",
            "execute_log_insights_query",
            "get_active_alarms",
            "get_alarm_history",
            "get_logs_insight_query_results",
            "get_metric_data",
            "get_metric_metadata",
        },
    ),
    "cloudtrail": ("awslabs.cloudtrail-mcp-server==0.1.2", {"lookup_events"}),
}
CREDENTIAL_PREFIXES = ("AZURE", "ARM_", "MSI_", "IDENTITY_", "KUBE", "AWS_", "GITHUB_", "SYSTEM_")


def find_server(name: str) -> dict:
    for path in sorted((ROOT / "mcp/configs").glob("*.example.json")):
        servers = json.loads(path.read_text(encoding="utf-8"))["mcpServers"]
        if name in servers:
            return servers[name]
    raise SystemExit(f"{name}: not in mcp/configs/*.example.json")


def expand(value: str, env: dict[str, str]) -> str:
    def replace(match: re.Match[str]) -> str:
        name, default = match[1], match[2]
        if name in env:
            return env[name]
        return "example" if default is None else default

    return re.sub(r"\$\{(\w+)(?::-([^}]*))?\}", replace, value)


def agent_tools(server: str) -> set[str]:
    """The server's tools in the frontmatter of any agent, whatever YAML quoting it uses."""
    pattern = re.compile(rf"(?<![\w-])mcp__{re.escape(server)}__([\w-]+)")
    names: set[str] = set()
    for path in (ROOT / ".claude/agents").glob("*.md"):
        front = re.match(r"---\n(.*?)\n---\n", path.read_text(encoding="utf-8"), re.S)
        names.update(pattern.findall(front[1]) if front else ())
    return names


def allowlist(args: list[str]) -> set[str]:
    return {args[i + 1] for i, arg in enumerate(args[:-1]) if arg == "--tool"}


class SessionError(Exception):
    """The server could not be started, did not answer, or answered with a protocol error."""


def text_of(result: dict) -> str:
    return " ".join(part.get("text", "") for part in result.get("content", []))


def free_port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def kill_tree(process: subprocess.Popen) -> None:
    """Kill a process that was started with `start_new_session`, and its children.

    Launchers such as npx start a child process. kill() would leave it running, and a reader of its
    output would wait forever.
    """
    if os.name == "nt":
        subprocess.run(  # noqa: S603
            ["taskkill", "/F", "/T", "/PID", str(process.pid)],  # noqa: S607
            capture_output=True,
            check=False,
        )
    else:
        with contextlib.suppress(OSError):
            os.killpg(process.pid, signal.SIGKILL)
    process.kill()


class Session:
    """A local stdio server from the example configuration, started without credentials."""

    def __init__(self, server: dict, home: str, extra: dict[str, str] | None = None) -> None:
        if "command" not in server:
            raise SessionError("only local servers can be checked")
        # linux-mcp refuses to start without the absolute path of a policy.
        # The AWS servers refuse to start without a config file that holds one profile.
        aws = Path(home).resolve() / "aws-config"
        aws.write_text("[profile check]\nregion = eu-west-2\n", encoding="utf-8")
        variables = {
            "LINUX_MCP_POLICY_PATH": str(EXAMPLE_POLICY),
            "AWS_MONITORING_CONFIG": str(aws),
            **os.environ,
        }
        command = expand(server["command"], variables)
        args = [expand(arg, variables) for arg in server.get("args", [])]
        env = {k: v for k, v in os.environ.items() if not k.upper().startswith(CREDENTIAL_PREFIXES)}
        env |= {k: expand(v, variables) for k, v in server.get("env", {}).items()}
        # "prod" and an empty profile keep the server away from any signed-in account. Other values
        # let Azure MCP fall back to an interactive sign-in, silently on Windows.
        env |= {
            "AZURE_CONFIG_DIR": home,
            "AZURE_TOKEN_CREDENTIALS": "prod",
            "KUBECONFIG": str(Path(home) / "none"),
            **(extra or {}),
        }
        executable = shutil.which(command)
        if not executable:
            raise SessionError(f"{command}: not found")
        self.process = subprocess.Popen(  # noqa: S603 - command comes from this repository's config
            [executable, *args],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            env=env,
            cwd=ROOT,
            start_new_session=os.name != "nt",
        )
        self.timed_out = False
        self.number = 0

    def __enter__(self) -> Session:
        client = {"name": "check", "version": "0"}
        version = {"protocolVersion": "2025-06-18", "capabilities": {}, "clientInfo": client}
        try:
            self.call("initialize", version)
            self.send({"method": "notifications/initialized"})
        except BaseException:
            self.__exit__()
            raise
        return self

    def __exit__(self, *_: object) -> None:
        kill_tree(self.process)
        self.process.wait()
        for pipe in (self.process.stdin, self.process.stdout):
            # Unsent input of a dead server cannot be flushed.
            with contextlib.suppress(OSError):
                pipe.close()

    def _expire(self) -> None:
        self.timed_out = True
        kill_tree(self.process)

    def send(self, message: dict) -> None:
        self.process.stdin.write((json.dumps({"jsonrpc": "2.0", **message}) + "\n").encode())
        self.process.stdin.flush()

    def request(self, method: str, params: dict) -> dict:
        """The server's reply, which holds a result or an error."""
        timer = threading.Timer(TIMEOUT_SECONDS, self._expire)
        timer.daemon = True
        timer.start()
        try:
            reply = self._exchange(method, params)
        finally:
            timer.cancel()
        if reply is None:
            label = f"{method} {params['name']}" if method == "tools/call" else method
            if self.timed_out:
                raise SessionError(f"{label}: no answer within {TIMEOUT_SECONDS} seconds")
            raise SessionError(f"{label}: the server closed the connection")
        return reply

    def _exchange(self, method: str, params: dict) -> dict | None:
        self.number += 1
        try:
            self.send({"id": self.number, "method": method, "params": params})
        except OSError:
            return None
        for line in self.process.stdout:
            try:
                reply = json.loads(line)
            except ValueError:
                continue
            if reply.get("id") == self.number:
                return reply
        return None

    def call(self, method: str, params: dict) -> dict:
        reply = self.request(method, params)
        if "error" in reply:
            raise SessionError(f"{method}: {reply['error']}")
        return reply["result"]

    def call_tool(self, name: str, arguments: dict) -> tuple[bool, str]:
        """Whether the tool succeeded, and its text. A protocol error is raised."""
        result = self.call("tools/call", {"name": name, "arguments": arguments})
        return not result.get("isError"), text_of(result)

    def tools(self) -> list[dict]:
        tools: list[dict] = []
        cursor = None
        while True:
            page = self.call("tools/list", {"cursor": cursor} if cursor else {})
            tools += page["tools"]
            cursor = page.get("nextCursor")
            if not cursor:
                return tools


def reviewed(name: str, server: dict) -> set[str]:
    package, tools = REVIEWED_TOOLS.get(name, ("", set()))
    return tools if package in server.get("args", []) else set()


def find_problems(
    tools: list[dict], wanted: set[str], allowed: set[str], known: frozenset[str] = frozenset()
) -> list[str]:
    read_only = {t["name"]: (t.get("annotations") or {}).get("readOnlyHint") for t in tools}
    problems = [f"{name}: not exposed by the server" for name in sorted(wanted - set(read_only))]
    problems += [
        f"{name}: not marked read-only"
        for name in sorted((wanted | allowed) & set(read_only))
        if read_only[name] is not True and not (read_only[name] is None and name in known)
    ]
    if allowed:
        problems += [f"{name}: in --tool but missing" for name in sorted(allowed - set(read_only))]
        problems += [f"{name}: exposed, not in --tool" for name in sorted(set(read_only) - allowed)]
    return problems


def main() -> int:
    if len(sys.argv) != 2:
        print(__doc__, file=sys.stderr)
        return 2
    name = sys.argv[1]
    server = find_server(name)
    try:
        with (
            tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as home,
            Session(server, home) as session,
        ):
            tools = session.tools()
    except SessionError as exc:
        print(f"{name}: {exc}", file=sys.stderr)
        return 1
    wanted = agent_tools(name)
    known = frozenset(reviewed(name, server))
    problems = find_problems(tools, wanted, allowlist(server.get("args", [])), known)
    print(
        "\n".join(problems) or f"{name}: {len(tools)} tools exposed, {len(wanted)} used by agents."
    )
    return bool(problems)


if __name__ == "__main__":
    sys.exit(main())
