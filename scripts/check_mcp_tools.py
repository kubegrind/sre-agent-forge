"""Start a configured MCP server without credentials and check the tools that agents rely on.

  python scripts/check_mcp_tools.py azure
  AKS_MCP_PATH=/path/to/aks-mcp python scripts/check_mcp_tools.py aks-mcp

Every tool an agent lists must exist and be marked read-only. If the configuration has a --tool
allowlist, the server must expose exactly those tools. Tools are only listed, never called.
azure-arm cannot be checked this way, because its tools appear only after sign-in.
"""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TIMEOUT_SECONDS = 240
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
    pattern = re.compile(rf"'mcp__{re.escape(server)}__([\w-]+)'")
    agents = (ROOT / ".claude/agents").glob("*.md")
    return {name for path in agents for name in pattern.findall(path.read_text(encoding="utf-8"))}


def allowlist(args: list[str]) -> set[str]:
    return {args[i + 1] for i, arg in enumerate(args[:-1]) if arg == "--tool"}


def list_tools(server: dict, home: str) -> list[dict]:
    if "command" not in server:
        raise SystemExit("only local servers can be checked")
    command = expand(server["command"], dict(os.environ))
    args = [expand(arg, dict(os.environ)) for arg in server.get("args", [])]
    env = {k: v for k, v in os.environ.items() if not k.upper().startswith(CREDENTIAL_PREFIXES)}
    env |= {k: expand(v, dict(os.environ)) for k, v in server.get("env", {}).items()}
    # "prod" and an empty profile keep the server away from any signed-in account. Other values let
    # Azure MCP fall back to an interactive sign-in, silently on Windows.
    env |= {
        "AZURE_CONFIG_DIR": home,
        "AZURE_TOKEN_CREDENTIALS": "prod",
        "KUBECONFIG": str(Path(home) / "none"),
    }
    executable = shutil.which(command)
    if not executable:
        raise SystemExit(f"{command}: not found")
    process = subprocess.Popen(  # noqa: S603 - command comes from this repository's config
        [executable, *args],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
        env=env,
    )
    timer = threading.Timer(TIMEOUT_SECONDS, process.kill)
    timer.start()

    def send(message: dict) -> None:
        process.stdin.write((json.dumps({"jsonrpc": "2.0", **message}) + "\n").encode())
        process.stdin.flush()

    def call(number: int, method: str, params: dict) -> dict:
        send({"id": number, "method": method, "params": params})
        for line in process.stdout:
            try:
                reply = json.loads(line)
            except ValueError:
                continue
            if reply.get("id") == number:
                if "error" in reply:
                    raise SystemExit(f"{method}: {reply['error']}")
                return reply["result"]
        raise SystemExit(f"{method}: the server closed the connection")

    try:
        client = {"name": "check", "version": "0"}
        version = {"protocolVersion": "2025-06-18", "capabilities": {}, "clientInfo": client}
        call(1, "initialize", version)
        send({"method": "notifications/initialized"})
        tools: list[dict] = []
        cursor, number = None, 2
        while True:
            page = call(number, "tools/list", {"cursor": cursor} if cursor else {})
            tools += page["tools"]
            cursor, number = page.get("nextCursor"), number + 1
            if not cursor:
                return tools
    finally:
        timer.cancel()
        if os.name == "nt":
            # npx.cmd starts a child process that kill() would leave running.
            subprocess.run(  # noqa: S603
                ["taskkill", "/F", "/T", "/PID", str(process.pid)],  # noqa: S607
                capture_output=True,
                check=False,
            )
        process.kill()
        process.wait()


def find_problems(tools: list[dict], wanted: set[str], allowed: set[str]) -> list[str]:
    read_only = {t["name"]: (t.get("annotations") or {}).get("readOnlyHint") for t in tools}
    problems = [f"{name}: not exposed by the server" for name in sorted(wanted - set(read_only))]
    problems += [
        f"{name}: not marked read-only"
        for name in sorted((wanted | allowed) & set(read_only))
        if read_only[name] is not True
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
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as home:
        tools = list_tools(server, home)
    wanted = agent_tools(name)
    problems = find_problems(tools, wanted, allowlist(server.get("args", [])))
    print(
        "\n".join(problems) or f"{name}: {len(tools)} tools exposed, {len(wanted)} used by agents."
    )
    return bool(problems)


if __name__ == "__main__":
    sys.exit(main())
