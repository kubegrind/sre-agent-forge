import json
import os
import subprocess
import sys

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
