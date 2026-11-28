"""Each test breaks a copy of the repo in one way and expects the validator to notice."""

import shutil
from pathlib import Path

import pytest
from validate_repo import validate

ROOT = Path(__file__).resolve().parent.parent
AGENT = ".claude/agents/kubernetes-troubleshooter.md"
SKILL = "skills/incident-response/SKILL.md"
CONFIG = "mcp/configs/claude-code.example.json"


@pytest.fixture
def repo(tmp_path):
    ignore = shutil.ignore_patterns(".venv", "__pycache__", ".pytest_cache", ".ruff_cache")
    for name in (".claude/agents", "docs", "mcp", "skills"):
        shutil.copytree(ROOT / name, tmp_path / name, ignore=ignore)
    for name in ("README.md", "LICENSE"):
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
        (CONFIG, "Bearer ${GITHUB_PAT}", "Bearer abc", "variable reference"),
        (CONFIG, "argocd-mcp@0.9.0", "argocd-mcp@latest", "pin a version"),
        ("mcp/configs/env.example", "GITHUB_PAT=", "GITHUB_PAT=abc", "must have no value"),
        ("mcp/configs/env.example", "GRAFANA_URL=", "OTHER_URL=", "not in env.example"),
    ],
)
def test_breakage_is_reported(repo, path, old, new, expected):
    file = repo / path
    text = file.read_text(encoding="utf-8")
    assert old in text
    file.write_text(text.replace(old, new), encoding="utf-8")
    assert any(expected in error for error in validate(repo))
