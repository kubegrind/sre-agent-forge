"""Each test breaks a copy of the repo in one way and expects the validator to notice."""

import shutil
from pathlib import Path

import pytest
from install_skills import load_lock
from validate_repo import validate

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
        (AGENT, "kubernetes-mcp__list_pods'", "kubernetes-mcp__list_podz'", "has no tool"),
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
        ("mcp/README.md", "catalog/ssh-fleet.md)", "catalog/none.md)", "broken link"),
        (
            SRE,
            "'mcp__azure__group_list'",
            "'mcp__azure__keyvault_secret_get'",
            "can return secrets",
        ),
        (SRE, "'mcp__azure__group_list'", "'mcp__azure__redis_list'", "--tool allowlist"),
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
            "not a reviewed",
        ),
        (OBSERVABILITY, "cloudtrail__lookup_events'", "cloudtrail__lake_query'", "not a reviewed"),
        (AWS, "cloudwatch-mcp-server==0.3.2", "cloudwatch-mcp-server==0.4.0", "reviewed version"),
        (AWS, "len(s) == 1 and ", "", "must refuse other profiles"),
        (AWS, "os.environ.pop(k)", "k", "must refuse other profiles"),
        (AWS, '"${AWS_MONITORING_CONFIG}"', '"~/.aws/config"', "from AWS_MONITORING_CONFIG only"),
        (AWS_POLICY, "logs:StartQuery", "logs:PutLogEvents", "is not a read action"),
        (AWS_POLICY, "cloudwatch:ListMetrics", "cloudwatch:*", "is not a read action"),
        (AWS_POLICY, "logs:Unmask", "logs:Other", "logs:Unmask must be denied"),
        (OBSERVABILITY, "'Skill'", "'Skill', 'Write'", "must not have Bash"),
        (OBSERVABILITY, "prometheus__ready'", "prometheus__quit'", "is not allowed"),
        (OBSERVABILITY, "prometheus__ready'", "prometheus__config'", "is not allowed"),
        (PROMETHEUS, "--mcp.tools=ready", "--mcp.tools=reload", "must name read tools"),
        (PROMETHEUS, "--mcp.tools=ready", "--mcp.tools=all", "must name read tools"),
        (PROMETHEUS, "--mcp.tools=ready", "--mcp.tools=ready,quit", "must name read tools"),
        (PROMETHEUS, "--no-dangerous", "--dangerous", "must use --no-dangerous"),
        (PROMETHEUS, "127.0.0.1:0", ":8080", "must use --web.listen-address"),
        (CONFIG, "--usage-stats=disabled", "--usage-stats=enabled", "grafana must use"),
        (CONFIG, '"--disable-write"', '"--debug"', "grafana must use"),
        (LINUX, "get_disk_usage'", "read_file'", "denied by the linux-mcp policy"),
        (ANSIBLE, "__jobs_list'", "__credentials_list'", "not in the read-only AAP toolset"),
        (ANSIBLE, "__jobs_list'", "__hosts_list'", "not in the read-only AAP toolset"),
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


def test_reserved_skill_name_is_reported(repo):
    (repo / "skills/azure-kusto").mkdir()
    assert any("reserved" in error for error in validate(repo))


def test_investigation_agents_have_no_shell():
    for path in (ROOT / ".claude/agents").glob("azure-*.md"):
        text = path.read_text(encoding="utf-8")
        assert ("'Bash'" in text) == (path.stem == "azure-infrastructure-engineer")
