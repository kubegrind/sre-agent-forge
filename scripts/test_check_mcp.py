import json
import os
import runpy
import subprocess
import sys
import time

import check_mcp_policy
import check_mcp_tools
import pytest


def tool(name, read_only=True):
    return {"name": name, "annotations": {"readOnlyHint": read_only}}


@pytest.mark.parametrize(
    ("tools", "wanted", "allowed", "expected"),
    [
        ([tool("a")], {"a"}, {"a"}, []),
        ([tool("a"), tool("w", False)], {"a"}, set(), []),
        ([tool("a")], {"a", "b"}, set(), ["b: not exposed by the server"]),
        ([tool("a", False)], {"a"}, set(), ["a: not marked read-only"]),
        ([{"name": "a"}], {"a"}, set(), ["a: not marked read-only"]),
        ([tool("a"), tool("b")], {"a"}, {"a"}, ["b: exposed, not in --tool"]),
        ([tool("a")], set(), {"a", "b"}, ["b: in --tool but missing"]),
    ],
)
def test_tool_problems(tools, wanted, allowed, expected):
    assert check_mcp_tools.find_problems(tools, wanted, allowed) == expected


def test_expand():
    assert check_mcp_tools.expand("${A:-b}/${C}", {"C": "c"}) == "b/c"
    assert check_mcp_tools.expand("${A}", {}) == "example"


def test_agents_use_only_allowed_azure_tools():
    args = check_mcp_tools.find_server("azure")["args"]
    used = check_mcp_tools.agent_tools("azure")
    assert used and used <= check_mcp_tools.allowlist(args)
    assert json.dumps(args).count("--read-only") == 1


@pytest.mark.parametrize("quote", ["'", '"', ""])
def test_agent_tools_do_not_depend_on_quotes(tmp_path, monkeypatch, quote):
    agents = tmp_path / ".claude/agents"
    agents.mkdir(parents=True)
    tools = [f"{quote}{name}{quote}" for name in ("mcp__a__x", "mcp__a__y-z", "mcp__a-b__other")]
    text = f"---\nname: n\ntools: [{', '.join(tools)}]\n---\n\nNever use mcp__a__body.\n"
    (agents / "n.md").write_text(text, encoding="utf-8")
    monkeypatch.setattr(check_mcp_tools, "ROOT", tmp_path)
    assert check_mcp_tools.agent_tools("a") == {"x", "y-z"}


# Answers each request after the seconds that it names. "hang" and "child" never answer, and
# "child" also leaves a child process that keeps the output open.
FAKE_SERVER = """
import json, subprocess, sys, time
for line in sys.stdin:
    message = json.loads(line)
    if "id" not in message:
        continue
    name = message["params"].get("name", "0")
    if name == "exit":
        break
    if name == "child":
        subprocess.Popen([sys.executable, "-c", "import time; time.sleep(60)"])
    if name in ("hang", "child"):
        time.sleep(60)
    time.sleep(float(name))
    key = "error" if name == "0.0" else "result"
    print("not json")
    print(json.dumps({"id": message["id"], key: {"name": name}}), flush=True)
"""


@pytest.fixture
def session(tmp_path, monkeypatch):
    monkeypatch.setattr(check_mcp_tools, "TIMEOUT_SECONDS", 4)
    server = {"command": sys.executable, "args": ["-c", FAKE_SERVER]}
    with check_mcp_tools.Session(server, str(tmp_path)) as session:
        yield session


def test_timeout_is_for_one_call(session):
    start = time.monotonic()
    for _ in range(3):
        assert session.call("tools/call", {"name": "1.5"}) == {"name": "1.5"}
    assert time.monotonic() - start > check_mcp_tools.TIMEOUT_SECONDS


@pytest.mark.parametrize("name", ["hang", "child"])
def test_call_without_an_answer_times_out(session, name):
    start = time.monotonic()
    expected = f"tools/call {name}: no answer within 4 seconds"
    with pytest.raises(check_mcp_tools.SessionError, match=expected):
        session.call("tools/call", {"name": name})
    assert time.monotonic() - start < 30


def test_closed_connection_is_not_called_a_timeout(session):
    for _ in range(2):
        with pytest.raises(check_mcp_tools.SessionError, match="exit: the server closed"):
            session.call("tools/call", {"name": "exit"})


def test_error_reply(session):
    assert session.request("tools/call", {"name": "0.0"})["error"] == {"name": "0.0"}
    with pytest.raises(check_mcp_tools.SessionError, match="tools/call"):
        session.call("tools/call", {"name": "0.0"})
    with pytest.raises(check_mcp_tools.SessionError, match="tools/call"):
        session.call_tool("0.0", {})


@pytest.mark.parametrize(
    ("result", "expected"),
    [
        ({"content": [{"text": "a"}, {"type": "image"}, {"text": "b"}]}, (True, "a  b")),
        ({"content": [{"text": "no"}], "isError": True}, (False, "no")),
        ({}, (True, "")),
    ],
)
def test_call_tool(session, monkeypatch, result, expected):
    monkeypatch.setattr(session, "call", lambda method, params: result)
    assert session.call_tool("a", {}) == expected


@pytest.mark.parametrize("main", ["tools", "policy"])
def test_session_error_is_reported_without_a_traceback(monkeypatch, capsys, main):
    def fail(*_):
        raise check_mcp_tools.SessionError("no answer")

    monkeypatch.setattr(check_mcp_tools, "Session", fail)
    if main == "tools":
        monkeypatch.setattr(sys, "argv", ["check_mcp_tools.py", "azure"])
        assert check_mcp_tools.main() == 1
    else:
        assert check_mcp_policy.main(["azure"]) == 1
    assert capsys.readouterr().err == "azure: no answer\n"


@pytest.mark.parametrize(
    ("script", "arguments"), [("collect.py", ["host"]), ("collect_cluster.py", ["config", "shop"])]
)
def test_collected_results_survive_a_later_failure(tmp_path, monkeypatch, script, arguments):
    class Failing:
        def __init__(self, *_):
            self.calls = 0

        def __enter__(self):
            return self

        def __exit__(self, *_):
            pass

        def call_tool(self, name, arguments):
            self.calls += 1
            if self.calls > 2:
                raise check_mcp_tools.SessionError("no answer")
            return True, name

    monkeypatch.setattr(check_mcp_tools, "Session", Failing)
    main = runpy.run_path(str(check_mcp_tools.ROOT / "tests/live/aws" / script))["main"]
    output = tmp_path / "out.json"
    with pytest.raises(check_mcp_tools.SessionError, match="no answer"):
        main([str(output), *arguments])
    saved = json.loads(output.read_text(encoding="utf-8"))
    assert len(saved["host"] if script == "collect.py" else saved) == 2


def test_policy_check_needs_a_known_server(capsys):
    assert check_mcp_policy.main(["unknown"]) == 2
    assert "linux-mcp" in capsys.readouterr().err


def test_aap_tool_names_are_unique():
    text = (check_mcp_policy.ROOT / "mcp/configs/aap-mcp.yaml").read_text(encoding="utf-8")
    names = [
        tool.split(".")[-1]
        for tool in check_mcp_policy.yaml.safe_load(text)["toolsets"]["sre_read_only"]
    ]
    assert len(names) == len(set(names))


@pytest.mark.parametrize("value", ["", "policy.yaml", "./policy.yaml", "missing", "folder"])
def test_linux_start_command_refuses_unsafe_policy_paths(tmp_path, value):
    """The guard runs before the server is imported, so this needs no server and no network."""
    (tmp_path / "policy.yaml").write_text("rules: []")
    value = {"missing": str(tmp_path / "missing.yaml"), "folder": str(tmp_path)}.get(value, value)
    result = run_guard(tmp_path, value)
    assert result.returncode and "must be the absolute path" in result.stderr


def test_linux_start_command_accepts_an_absolute_policy_path(tmp_path):
    (tmp_path / "policy.yaml").write_text("rules: []")
    result = run_guard(tmp_path, str(tmp_path / "policy.yaml"))
    # The guard lets it through, and only the missing server package stops it.
    assert "ModuleNotFoundError" in result.stderr


def run_guard(folder, value):
    args = check_mcp_tools.find_server("linux-mcp")["args"]
    command = [sys.executable, *args[args.index("python") + 1 :]]
    assert command[1] == "-I"
    env = {**os.environ, "LINUX_MCP_POLICY_PATH": value}
    return subprocess.run(
        command, cwd=folder, env=env, capture_output=True, text=True, check=False, timeout=60
    )
