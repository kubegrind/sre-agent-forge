"""Each test breaks a copy of the repo in one way and expects the validator to notice."""

import json
import shutil
from pathlib import Path

import pytest
import server_rules
from install_skills import load_lock
from validate_repo import (
    DENIED_LINUX_TOOLS,
    MCP_TOOL,
    WRITE_WORD,
    allowed_tools,
    check_aap_config,
    check_mcp_tool,
    custom_tools,
    front_matter,
    validate,
)

ROOT = Path(__file__).resolve().parent.parent
AGENT = ".claude/agents/kubernetes-troubleshooter.md"
SKILL = "skills/incident-response/SKILL.md"
CONFIG = "mcp/configs/claude-code.example.json"
AZURE = "mcp/configs/azure-mcp.example.json"
SRE = ".claude/agents/azure-sre.md"
LINUX = ".claude/agents/linux-sre.md"
ANSIBLE = ".claude/agents/ansible-automation-engineer.md"
AI = ".claude/agents/ai-inference-sre.md"
LINUX_CONFIG = "mcp/configs/linux-mcp.example.json"
OBSERVABILITY = ".claude/agents/observability-sre.md"
PROMETHEUS = "mcp/configs/prometheus-mcp.example.json"
AWS = "mcp/configs/aws-monitoring.example.json"
AWS_POLICY = "mcp/configs/aws-monitoring-policy.json"
LOCK = "skills/upstream.lock.json"
AAP = "mcp/configs/aap-mcp.yaml"
POLICY = "mcp/configs/linux-mcp-policy.example.yaml"
AKS = ".claude/agents/azure-kubernetes-troubleshooter.md"


@pytest.fixture
def repo(tmp_path):
    ignore = shutil.ignore_patterns(".venv", "__pycache__", ".pytest_cache", ".ruff_cache")
    vendor = load_lock()["skills"]
    for name in (".claude/agents", "docs", "mcp", "skills"):
        shutil.copytree(ROOT / name, tmp_path / name, ignore=ignore)
    for name in vendor:
        shutil.rmtree(tmp_path / "skills" / name, ignore_errors=True)
    for name in ("README.md", "LICENSE", ".gitignore"):
        shutil.copy(ROOT / name, tmp_path)
    return tmp_path


def test_repository_is_valid(repo):
    assert validate(repo) == []


@pytest.mark.parametrize(
    ("path", "old", "new", "expected"),
    [
        (AGENT, "name: kubernetes-troubleshooter", "name: other", "name must be"),
        (AGENT, "'mcp__kubernetes-mcp__list_pods'", "'mcp__kubernetes-mcp__*'", "not a known tool"),
        (
            AGENT,
            "kubernetes-mcp__list_pods'",
            "kubernetes-mcp__list_podz'",
            "not an allowed read tool",
        ),
        (AGENT, "argocd__get_application'", "argocd__sync_application'", "write tool"),
        (AGENT, "'mcp__argocd__list_", "'mcp__unknown__list_", "not in the example config"),
        (AGENT, "## Escalation", "## Other", "Escalation"),
        (AGENT, "- `aws-eks-ecs-ops`", "- `missing-skill`", "unknown skill"),
        (SKILL, "name: incident-response", "name: [", "invalid frontmatter"),
        (SKILL, "## When Not to Use", "## Nope", "When Not to Use"),
        ("README.md", "`log-triage-agent`", "`gone`", "log-triage-agent is not listed"),
        ("skills/README.md", "- incident-response,", "- gone,", "not listed"),
        ("mcp/catalog/github.md", "## Security", "## Other", "Security"),
        ("mcp/catalog/github.md", "`incident-responder`", "`nobody`", "unknown 'nobody'"),
        ("mcp/README.md", "catalog/README.md)", "catalog/none.md)", "broken link"),
        (
            SRE,
            "'mcp__azure__group_list'",
            "'mcp__azure__keyvault_secret_get'",
            "can return secrets",
        ),
        (SRE, "'mcp__azure__group_list'", "'mcp__azure__redis_list'", "not an allowed read tool"),
        (AKS, "'mcp__aks-mcp__aks_detector'", "'mcp__aks-mcp__call_kubectl'", "can return secrets"),
        (SRE, "- `azure-diagnostics`", "- `azure-deploy`", "unknown skill 'azure-deploy'"),
        (AZURE, '"--read-only"', '"--debug"', "must use --read-only"),
        (AZURE, '"--disable-proxy-tools"', '"--debug"', "must use --disable-proxy-tools"),
        (AZURE, '"group_list"', '"keyvault_secret_get"', "can return secrets"),
        ("mcp/configs/azure-aks-mcp.example.json", "readonly", "admin", "access-level readonly"),
        ("mcp/configs/azure-devops-mcp.example.json", "mcp@2.11.0", "mcp@latest", "pin a version"),
        ("mcp/configs/azure-environment.example", "AKS_MCP_PATH=", "AKS_MCP_PATH=x", "no value"),
        (LOCK, '"commit": "', '"commit": "x', "full SHA"),
        (LOCK, '"status": "approved"', '"status": "review-required"', "not 'approved'"),
        (LOCK, '"exception": ', '"old": ', "without a recorded exception"),
        (LOCK, "SkillSpector 2.13.7", "SkillSpector 2.14.0", "must be reviewed with"),
        (LOCK, '"scanner": ', '"old": ', "must be reviewed with"),
        ("docs/upstream-skills.md", ") 2.13.7 without", ") 2.14.0 without", "SkillSpector version"),
        (LOCK, '"root_sha256": ', '"old": ', "signature verification must stay on"),
        (LOCK, '"license_files": ', '"old": ', "license_files is missing"),
        (LOCK, '"label": "official"', '"label": "trusted"', "label must be"),
        (LOCK, '"local_modifications": ', '"old": ', "local_modifications is missing"),
        (LOCK, '"host-fact-inspector": ', '"resolution-advisor": ', "is rejected"),
        (LOCK, '"aks-known-issues": ', '"azure-kusto": ', "defines a name twice"),
        ("docs/upstream-skills.md", "| `dynamo-troubleshoot` |", "| x |", "is not listed"),
        ("docs/upstream-skills.md", "de63a5c968f1", "000000000000", "locked commit of nvidia"),
        (LOCK, '"integration": "guidance-only"', '"integration": "maybe"', "integration must be"),
        (LOCK, '"installed_sha256": ', '"old": ', "needs installed_sha256"),
        (LOCK, '"reason": "SKILL.md links', '"old": "', "needs a reason"),
        ("docs/overlays/aap-output-format.md", "# Report format", "# Other", "does not match"),
        ("docs/upstream-skills.md", "**Guidance only**", "Live", "marked as guidance only"),
        (AI, "guidance only: no live Run:ai access", "needs Run:ai", "marked as guidance only"),
        (LINUX_CONFIG, '"${LINUX_MCP_POLICY_PATH}"', '""', "must keep its pin, policy"),
        (
            LINUX_CONFIG,
            "${LINUX_MCP_POLICY_PATH}",
            "${LINUX_MCP_POLICY_PATH:-mcp/configs/linux-mcp-policy.example.yaml}",
            "must keep its pin, policy",
        ),
        (LINUX_CONFIG, "os.path.isabs(p) and ", "", "must keep its pin, policy"),
        (LINUX, "'Skill'", "'Skill', 'Bash'", "must not have Bash"),
        (
            LINUX,
            "cloudwatch__get_active_alarms'",
            "cloudwatch__cancel_logs_insight_query'",
            "not an allowed read tool",
        ),
        (
            OBSERVABILITY,
            "cloudtrail__lookup_events'",
            "cloudtrail__lake_query'",
            "not an allowed read tool",
        ),
        (AWS, "cloudwatch-mcp-server==0.3.2", "cloudwatch-mcp-server==0.4.0", "reviewed version"),
        (AWS, "len(s) == 1 and ", "", "must refuse other profiles"),
        (AWS, "os.environ.pop(k)", "k", "must refuse other profiles"),
        (AWS, '"${AWS_MONITORING_CONFIG}"', '"~/.aws/config"', "from AWS_MONITORING_CONFIG only"),
        (AWS_POLICY, "logs:StartQuery", "logs:PutLogEvents", "is not a read action"),
        (AWS_POLICY, "cloudwatch:ListMetrics", "cloudwatch:*", "is not a read action"),
        (AWS_POLICY, "logs:Unmask", "logs:Other", "logs:Unmask must be denied"),
        (OBSERVABILITY, "'Skill'", "'Skill', 'Write'", "must not have Write"),
        (SRE, "'Skill'", "'Skill', 'Bash'", "must not have Bash"),
        (SRE, "'Skill'", "'Skill', Bash", "must not have Bash"),
        (SRE, "'Skill'", "'Skill', \"Bash\"", "must not have Bash"),
        (AGENT, "'Skill'", "'Skill', Write", "must not have Write"),
        (OBSERVABILITY, "prometheus__ready'", "prometheus__quit'", "not an allowed read tool"),
        (OBSERVABILITY, "prometheus__ready'", "prometheus__config'", "not an allowed read tool"),
        (PROMETHEUS, "--mcp.tools=ready", "--mcp.tools=reload", "must name read tools"),
        (PROMETHEUS, "--mcp.tools=ready", "--mcp.tools=all", "must name read tools"),
        (PROMETHEUS, "--mcp.tools=ready", "--mcp.tools=ready,quit", "must name read tools"),
        (PROMETHEUS, "--no-dangerous", "--dangerous", "must use --no-dangerous"),
        (PROMETHEUS, "127.0.0.1:0", ":8080", "must use --web.listen-address"),
        (CONFIG, "--usage-stats=disabled", "--usage-stats=enabled", "grafana: must use"),
        (CONFIG, '"--disable-write"', '"--debug"', "grafana: must use"),
        (LINUX, "get_disk_usage'", "read_file'", "not an allowed read tool"),
        (ANSIBLE, "__jobs_list'", "__credentials_list'", "not an allowed read tool"),
        (ANSIBLE, "__jobs_list'", "__hosts_list'", "not an allowed read tool"),
        (AAP, "allow_write_operations: false", "allow_write_operations: true", "must be false"),
        (AAP, "controller.jobs_list", "controller.job_templates_launch_create", "allowed read"),
        (AAP, "controller.jobs_list", "controller.jobs_stdout_retrieve", "allowed read"),
        ("mcp/configs/aap-mcp.example.json", "/mcp/sre_read_only", "/mcp", "sre_read_only"),
        (POLICY, '"-read_file", ', "", "read_file must be denied"),
        (POLICY, '"*.example.com"', '"*"', "too broad"),
        ("mcp/configs/linux-mcp.example.json", '"fixed"', '"both"', "must keep its pin"),
        ("mcp/configs/linux-mcp.example.json", "server==1.8.0", "server", "must keep its pin"),
        (".gitignore", "/skills/azure-kusto/", "", "/skills/azure-kusto/ is missing"),
        ("docs/azure.md", "| `azure-kusto` |", "| x |", "azure-kusto is not listed"),
        (CONFIG, "Bearer ${GITHUB_PAT}", "Bearer abc", "variable reference"),
        (CONFIG, "argocd-mcp@0.9.0", "argocd-mcp@latest", "pin a version"),
        (CONFIG, "argocd-mcp@0.9.0", "argocd-mcp", "pin a version"),
        (CONFIG, "mcp-grafana@2.2.0", "mcp-grafana", "pin a version"),
        (CONFIG, "terraform-mcp-server:1.4.1", "terraform-mcp-server", "pin a version"),
        (CONFIG, '"MCP_READ_ONLY": "true"', '"MCP_READ_ONLY": "false"', "argocd: must set"),
        (CONFIG, '"MCP_READ_ONLY"', '"OTHER"', "argocd: must set"),
        (CONFIG, "/mcp/readonly", "/mcp/", "github: must use the read-only endpoint"),
        (CONFIG, '"--read-only"', '"--debug"', "aws-mcp: must use --read-only"),
        ("mcp/configs/env.example", "GITHUB_PAT=", "GITHUB_PAT=abc", "must have no value"),
        ("mcp/configs/env.example", "GRAFANA_URL=", "OTHER_URL=", "not in an environment example"),
    ],
)
def test_breakage_is_reported(repo, path, old, new, expected):
    file = repo / path
    text = file.read_text(encoding="utf-8")
    assert old in text
    file.write_text(text.replace(old, new), encoding="utf-8")
    assert any(expected in error for error in validate(repo))


def test_broken_or_missing_lock_file_is_reported(repo):
    path = repo / LOCK
    path.write_text(path.read_text(encoding="utf-8")[:-20], encoding="utf-8")
    assert any("not valid JSON" in error for error in validate(repo))
    path.unlink()
    assert any("upstream.lock.json" in error for error in validate(repo))


def test_drift_between_copied_server_code_is_reported(repo):
    path = repo / "mcp/custom/docker-mcp/src/docker_mcp/redaction.py"
    path.write_text(path.read_text(encoding="utf-8") + "\n# changed\n", encoding="utf-8")
    assert any("redaction.py: differs" in error for error in validate(repo))


def test_tools_of_custom_servers_are_read_from_their_code():
    assert {"list_pods", "get_pod_logs"} <= custom_tools(ROOT, "kubernetes-mcp")
    assert {"inspect_container", "get_events"} <= custom_tools(ROOT, "docker-mcp")
    assert "audited" not in custom_tools(ROOT, "docker-mcp")


def test_reserved_skill_name_is_reported(repo):
    (repo / "skills/azure-kusto").mkdir()
    assert any("reserved" in error for error in validate(repo))


@pytest.mark.parametrize(
    ("command", "args", "pinned"),
    [
        ("npx", ["-y", "@azure/mcp@3.0.0", "server"], True),
        ("npx", ["-y", "a@1.2.3-beta.1"], True),
        ("npx", ["-y", "a@^1.2.3"], False),
        ("npx", ["-y", "a@1"], False),
        ("npx", ["-y", "a@next"], False),
        ("npx", ["-y", "a", "b@1.2.3"], False),
        ("npx", ["-p", "a", "b@1.2.3"], False),
        ("npx", ["--package=a@1.2.3", "a"], True),
        ("npx.cmd", ["-y", "a"], False),
        ("npx", ["-y"], False),
        ("uvx", ["a==1.2.3"], True),
        ("uvx", ["a[x]==1.2rc1"], True),
        ("uvx", ["a>=1.2.3"], False),
        ("uvx", ["a==1.*"], False),
        ("uvx", ["--python", "3.13", "a"], False),
        ("uvx", ["--python", "3.13", "--from", "a==1.2.3", "python"], True),
        ("uvx", ["--from", "a", "python"], False),
        ("uvx", ["--with", "b", "a==1.2.3"], False),
        ("uvx", ["--with", "b==1.2.3", "a"], False),
        ("uvx", ["--from", "git+https://example.com/a@" + "0" * 40, "a"], True),
        ("uvx", ["--from", "git+https://example.com/a@main", "a"], False),
        ("docker", ["run", "-i", "--rm", "o/a:1.4.1"], True),
        ("docker", ["run", "-e", "KEY", "localhost:5000/a:1.4.1"], True),
        ("docker", ["run", "o/a@sha256:" + "0" * 64], True),
        ("docker", ["run", "o/a:latest"], False),
        ("docker", ["run", "o/a", "x:1.4.1"], False),
        ("docker", ["run", "localhost:5000/a"], False),
        ("${AKS_MCP_PATH}", ["--access-level", "readonly"], True),
    ],
)
def test_launched_packages_are_pinned(command, args, pinned):
    assert (not server_rules.pins({"command": command, "args": args})) == pinned


def configured():
    servers = {}
    for path in (ROOT / "mcp/configs").glob("*.example.json"):
        servers |= json.loads(path.read_text(encoding="utf-8"))["mcpServers"]
    return servers


def test_rules_and_configured_servers_match():
    assert server_rules.SERVER_RULES.keys() == configured().keys()
    assert all(server_rules.SERVER_RULES.values())


@pytest.mark.parametrize("name", server_rules.SERVER_RULES)
def test_another_program_under_a_known_name_is_reported(name):
    assert server_rules.problems(name, configured()[name]) == []
    for other in (
        {"command": "npx", "args": ["-y", "other@1.0.0", "--read-only"]},
        {"command": "other", "args": []},
        {"type": "http", "url": "https://example.com/mcp"},
    ):
        assert server_rules.problems(name, other), other


@pytest.mark.parametrize(
    ("name", "change", "expected"),
    [
        ("terraform", {"env": {"TFE_TOKEN": "${TFE_TOKEN}"}}, "must not receive credentials"),
        (
            "terraform",
            {"args": ["run", "--env=TFE_TOKEN", "hashicorp/terraform-mcp-server:1.4.1"]},
            "must not receive credentials",
        ),
        (
            "azure-devops",
            {"args": ["-y", "@azure-devops/mcp@2.11.0", "o", "-d", "core", "wiki"]},
            "must limit -d",
        ),
        ("azure-devops", {"args": ["-y", "@azure-devops/mcp@2.11.0", "o"]}, "must limit -d"),
        ("azure-arm", {"args": ["-y", "@azure/mcp@3.0.0", "--read-only"]}, "must use --tool"),
        ("aks-mcp", {"args": ["--access-level", "admin", "readonly"]}, "access-level readonly"),
        (
            "coolify",
            {"headers": {"Authorization": "Bearer ${COOLIFY_ROOT_TOKEN}"}},
            "must use COOLIFY_READ_TOKEN",
        ),
        ("kubernetes-mcp", {"args": ["run", "kubernetes-mcp"]}, "must run the locked kubernetes"),
        ("docker-mcp", {"args": ["run", "docker-mcp"]}, "must run the locked docker-mcp"),
        (
            "docker-mcp",
            {"env": {"DOCKER_MCP_HOST": "unix:///var/run/docker.sock"}},
            "must take DOCKER_MCP_HOST from the environment",
        ),
        ("docker-docs", {"url": "https://example.com/mcp"}, "must use https://ai-backend"),
    ],
)
def test_weakened_server_is_reported(name, change, expected):
    found = server_rules.problems(name, {**configured()[name], **change})
    assert any(expected in problem for problem in found), found


def test_renamed_server_is_reported(repo):
    """Renaming a server in the configuration and in every agent must not lose its rules."""
    for path in (repo / CONFIG, *(repo / ".claude/agents").glob("*.md")):
        text = path.read_text(encoding="utf-8").replace('"argocd": {', '"argocd-two": {')
        text = text.replace("mcp__argocd__", "mcp__argocd-two__").replace(
            "`argocd`", "`argocd-two`"
        )
        path.write_text(
            text.replace('"MCP_READ_ONLY": "true"', '"MCP_READ_ONLY": "false"'), "utf-8"
        )
    errors = validate(repo)
    assert any("argocd-two: has no rules" in error for error in errors)
    assert any("mcp__argocd-two__get_application is not an allowed" in error for error in errors)


def test_investigation_agents_have_no_shell():
    for path in (ROOT / ".claude/agents").glob("azure-*.md"):
        tools = front_matter(path, [])[0]["tools"]
        assert ("Bash" in tools) == (path.stem == "azure-infrastructure-engineer")


def used_tools():
    used = {}
    for path in (ROOT / ".claude/agents").glob("*.md"):
        for tool in front_matter(path, [])[0]["tools"]:
            if match := MCP_TOOL.fullmatch(tool):
                used.setdefault(match[1], set()).add(match[2])
    return used


@pytest.mark.parametrize("server", server_rules.SERVER_RULES)
def test_a_tool_that_nobody_allowed_is_reported(server):
    """Names without a write verb must not pass either."""
    servers = configured()
    allowed = allowed_tools(ROOT, servers, check_aap_config(ROOT, []))
    for name in ("harmless", "aws___call_aws", "repo_vote", "server", "core"):
        errors = []
        check_mcp_tool(Path("a.md"), f"mcp__{server}__{name}", servers, allowed, errors)
        assert any("not an allowed read tool" in error for error in errors), name


@pytest.mark.parametrize("server", server_rules.AGENT_TOOLS)
def test_listed_tools_are_used_and_the_server_is_known(server):
    """An unused entry would allow a tool that no agent needs."""
    assert server in server_rules.SERVER_RULES
    assert server_rules.AGENT_TOOLS[server] == used_tools()[server]


def test_denied_tools_are_in_no_allowlist():
    assert not server_rules.AGENT_TOOLS["linux-mcp"] & set(DENIED_LINUX_TOOLS)
    prometheus = server_rules.agent_tools_of("prometheus", {"args": ["--mcp.tools=quit"]})
    assert not prometheus & server_rules.DENIED_PROMETHEUS_TOOLS


@pytest.mark.parametrize(
    "name", ["put_x", "modify_x", "x_terminate", "drain-node", "enable_x", "approve", "restore_db"]
)
def test_write_verbs_are_recognized(name):
    assert WRITE_WORD.search(name)
