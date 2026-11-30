"""Structure, limits and selection rules of the CloudWatch and Azure Monitor integration.

tests/live/run_aws_monitoring.py runs the real servers against a simulated AWS. These tests check
files, not a model's reasoning.
"""

import json
import os
import re
import subprocess
import sys
from pathlib import Path

import check_mcp_tools
import install_skills
import pytest
import query_examples
import validate_repo
import yaml

ROOT = Path(__file__).resolve().parent.parent
DATA = yaml.safe_load((ROOT / "tests/cloud/scenarios.yaml").read_text(encoding="utf-8"))
SCENARIOS = {scenario["name"]: scenario for scenario in DATA["scenarios"]}
LOCK = install_skills.load_lock()
POLICY = json.loads((ROOT / "mcp/configs/aws-monitoring-policy.json").read_text(encoding="utf-8"))
KQL, INSIGHTS = query_examples.kql(), query_examples.insights()
AWS_AGENTS = ("incident-responder", "observability-sre", "linux-sre", "kubernetes-troubleshooter")
AZURE_AGENTS = (
    "azure-sre",
    "azure-kubernetes-troubleshooter",
    "azure-infrastructure-engineer",
    "incident-responder",
    "observability-sre",
)


def agent(name: str) -> tuple[list[str], str]:
    data, body = validate_repo.front_matter(ROOT / f".claude/agents/{name}.md", [])
    return data["tools"], body


def skills_of(body: str) -> set[str]:
    section = body.split("## Skills")[1]
    return {
        n
        for line in section.splitlines()
        for n in re.findall(r"`([a-z0-9-]+)`", line.split("—")[0])
    }


@pytest.mark.parametrize("name", AWS_AGENTS)
def test_aws_agents_have_the_skill_tools_and_limits(name):
    tools, body = agent(name)
    assert "aws-cloudwatch" in skills_of(body)
    for tool in ("get_active_alarms", "get_metric_data", "execute_log_insights_query"):
        assert f"mcp__cloudwatch__{tool}" in tools
    assert "never pass `profile_name`" in body
    # cloudtrail answers from us-east-1 otherwise, and an empty answer looks like "no change".
    assert re.search(r"\balways pass `region`", body, re.I)
    assert "`unmask`" in body and "aws-monitoring-policy.json" in body


@pytest.mark.parametrize("name", AZURE_AGENTS)
def test_azure_agents_have_the_skill_and_read_tools(name):
    tools, body = agent(name)
    assert "azure-monitor" in skills_of(body)
    for tool in ("monitor_metrics_query", "monitor_activitylog_list"):
        assert f"mcp__azure__{tool}" in tools
    assert any(t.startswith("mcp__azure__monitor_") and t.endswith("log_query") for t in tools)
    assert "mcp__microsoft-learn__microsoft_docs_fetch" in tools


def test_selection_rules_name_infrastructure_and_skill():
    _, body = agent("observability-sre")
    table = body.split("| Infrastructure | Skill |")[1].split("For Prometheus and Grafana")[0]
    aws = next(line for line in table.splitlines() if "AWS" in line)
    azure = next(line for line in table.splitlines() if "Azure" in line)
    assert "`aws-cloudwatch`" in aws and "azure" not in aws.lower()
    assert "`azure-incident-response`" in azure and "`azure-monitor`" in azure
    assert "aws-cloudwatch" not in azure
    for name, words in (("linux-sre", "EC2"), ("kubernetes-troubleshooter", "EKS")):
        line = next(x for x in agent(name)[1].splitlines() if "load `aws-cloudwatch`" in x)
        assert words in line


def test_descriptions_let_skills_be_discovered():
    text = query_examples.INSIGHTS.read_text(encoding="utf-8")
    description = re.search(r"^description: (.*)$", text, re.M)[1]
    for word in ("CloudWatch", "EC2", "EKS", "alarm", "Logs Insights", "Read-only"):
        assert word in description
    assert {"aws-cloudwatch", "aws-investigation", "azure-monitor"} <= LOCK["skills"].keys()


def test_no_agent_can_change_monitoring():
    for path in (ROOT / ".claude/agents").glob("*.md"):
        tools = re.findall(
            r"mcp__(?:cloudwatch|cloudtrail|azure)__([\w-]+)", path.read_text("utf-8")
        )
        for tool in tools:
            assert not re.search(
                r"put_|create|delete|update|cancel|recommend_index|batch$|lake", tool
            )


def test_skill_warns_about_the_wrong_region():
    text = query_examples.INSIGHTS.read_text(encoding="utf-8")
    assert "**Always pass `region` to every tool.**" in text
    assert "`lookup_events` is empty | Check the region first" in text
    assert "wrong-region" in SCENARIOS


# --- workflow


@pytest.mark.parametrize("path", [query_examples.INSIGHTS, query_examples.KQL])
def test_workflow_covers_every_step(path):
    text = path.read_text(encoding="utf-8").lower()
    for word in (
        "symptom",
        "metrics",
        "logs",
        "alarm" if path == query_examples.INSIGHTS else "alert",
        "trace",
        "changes",
        "timeline",
        "cause",
        "evidence",
        "confidence",
        "rollback",
    ):
        assert re.search(rf"\b{word}", text), word
    assert "unknown" in text or "not measured" in text


@pytest.mark.parametrize("name", SCENARIOS)
def test_scenario_is_complete(name):
    scenario = SCENARIOS[name]
    assert DATA["kind"] == "simulated" and scenario["cloud"] in ("aws", "azure", "both")
    for key in ("prompt", "conclusion", "not_proven", "recommendation"):
        assert len(scenario[key]) > 4, key
    assert scenario["evidence"]
    for name_ in scenario["agents"]:
        tools, body = agent(name_)
        names = {tool.split("__")[-1] for tool in tools}
        missing = set(scenario["steps"]) - names
        # An agent that lacks one step names the gap; the first agent must have them all.
        assert not missing or name_ != scenario["agents"][0], missing
        assert set(scenario["skills"]) & skills_of(body)
    for query in scenario.get("queries", []):
        assert query in (INSIGHTS if scenario["cloud"] != "azure" else KQL)


def test_every_agent_has_a_scenario():
    used = {name for scenario in SCENARIOS.values() for name in scenario["agents"]}
    assert used >= set(AWS_AGENTS) | set(AZURE_AGENTS)
    assert {"missing-credentials", "permission-denied", "secret-in-log"} <= SCENARIOS.keys()


# --- queries


@pytest.mark.parametrize("name", KQL)
def test_kql_is_bounded_and_reads_only(name):
    query = KQL[name]
    assert re.search(r"\| take \d+$", query)
    assert name == "alerts-fired" or "TimeGenerated > ago(" in query
    assert not re.search(r"^\s*\.|externaldata|http_request|evaluate\s", query, re.M)


@pytest.mark.parametrize("name", INSIGHTS)
def test_insights_is_bounded_and_never_unmasks(name):
    query = INSIGHTS[name]
    assert re.search(r"\| limit \d+$", query)
    assert "unmask" not in query and "SOURCE" not in query
    known = r"fields|filter|stats|sort|parse|pattern|limit|display|dedup"
    assert all(re.match(rf"(?:\| )?(?:{known})\b", line) for line in query.splitlines())


def test_bad_examples_are_reported():
    for text in ("x\n", "// a\n", "// a\nT\n\n// a\nT\n"):
        with pytest.raises(ValueError, match="bad example"):
            query_examples.named(text, "// ")


# --- AWS servers


@pytest.mark.parametrize("server", ["cloudwatch", "cloudtrail"])
@pytest.mark.parametrize(
    ("config", "expected"),
    [
        (None, "must be the absolute path"),
        ("", "must be the absolute path"),
        ("relative", "must be the absolute path"),
        ("[profile a]\n[profile b]\n", "exactly one profile"),
        ("[default]\nregion = eu-west-2\n", "exactly one profile"),
        ("[sso-session s]\n", "exactly one profile"),
        ("[profile a]\nsource_profile = admin\n", "source_profile is not allowed"),
        ("[profile a]\nregion = eu-west-2\n", "No module named"),
        ("[profile a]\nsso_session = s\n[sso-session s]\nsso_region = x\n", "No module named"),
    ],
)
def test_aws_servers_accept_only_one_profile(tmp_path, server, config, expected):
    """The guard runs before the server is imported, so this needs no server and no account."""
    path = tmp_path / "config"
    env = {key: value for key, value in os.environ.items() if key != "AWS_MONITORING_CONFIG"}
    if config and config != "relative":
        path.write_text(config, encoding="utf-8")
        env["AWS_MONITORING_CONFIG"] = str(path)
    elif config is not None:
        (tmp_path / "relative").write_text("[profile a]\n", encoding="utf-8")
        env["AWS_MONITORING_CONFIG"] = config
    args = check_mcp_tools.find_server(server)["args"]
    command = [sys.executable, *args[args.index("python") + 1 :]]
    result = subprocess.run(
        command,
        cwd=tmp_path,
        env=env,
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
    )
    assert result.returncode
    last = [line for line in result.stderr.splitlines() if line.strip()][-1]
    assert expected in last


@pytest.mark.parametrize("server", ["cloudwatch", "cloudtrail"])
def test_other_credentials_are_dropped(tmp_path, server):
    path = tmp_path / "config"
    path.write_text("[profile only]\nregion = eu-west-2\n", encoding="utf-8")
    code = check_mcp_tools.find_server(server)["args"][-1]
    code = code.split("sys.argv")[0] + "import json; print(json.dumps(dict(os.environ)))"
    env = {
        **os.environ,
        "AWS_MONITORING_CONFIG": str(path),
        "AWS_ACCESS_KEY_ID": "EXAMPLE",
        "AWS_SECRET_ACCESS_KEY": "EXAMPLE",
        "AWS_PROFILE": "admin",
        "AWS_ENDPOINT_URL": "http://example.com",
    }
    result = subprocess.run(
        [sys.executable, "-I", "-c", code], env=env, capture_output=True, text=True, check=True
    )
    left = {k: v for k, v in json.loads(result.stdout).items() if k.startswith("AWS_")}
    assert left.pop("AWS_MONITORING_CONFIG") == left.pop("AWS_CONFIG_FILE") == str(path)
    assert left == {
        "AWS_SHARED_CREDENTIALS_FILE": os.devnull,
        "AWS_PROFILE": "only",
        "AWS_EC2_METADATA_DISABLED": "true",
    }


def test_unannotated_tools_need_a_review_of_this_version():
    server = check_mcp_tools.find_server("cloudwatch")
    known = check_mcp_tools.reviewed("cloudwatch", server)
    assert "get_active_alarms" in known and "cancel_logs_insight_query" not in known
    newer = {"args": [a.replace("==0.3.2", "==0.4.0") for a in server["args"]]}
    assert check_mcp_tools.reviewed("cloudwatch", newer) == set()
    plain = [{"name": "get_active_alarms"}]
    wanted = {"get_active_alarms"}
    assert check_mcp_tools.find_problems(plain, wanted, set(), frozenset(known)) == []
    assert check_mcp_tools.find_problems(plain, wanted, set())
    writing = [{"name": "get_active_alarms", "annotations": {"readOnlyHint": False}}]
    assert check_mcp_tools.find_problems(writing, wanted, set(), frozenset(known))


def test_policy_allows_reads_and_denies_unmasking():
    allowed = {a for s in POLICY["Statement"] if s["Effect"] == "Allow" for a in s["Action"]}
    denied = {a for s in POLICY["Statement"] if s["Effect"] == "Deny" for a in s["Action"]}
    assert denied == {"logs:Unmask"}
    assert not any(
        re.search(r":(?:Put|Create|Delete|Set|Enable|Disable|Tag|Stop)", a) for a in allowed
    )
    assert {"logs:StartQuery", "cloudwatch:GetMetricData", "cloudtrail:LookupEvents"} <= allowed


# --- partial upstream skill


def test_cloudwatch_skill_holds_no_script_and_no_rejected_part():
    entry = LOCK["skills"]["aws-cloudwatch"]
    assert all(name.endswith(".md") for name in entry["include"])
    for name in ("promql.md", "log-insights.md", "dynamic-instrumentation.md", "profiles.md"):
        assert name not in entry["include"]
    assert entry["path"].endswith("references/cloudwatch")
    assert "aws-observability" in LOCK["rejected"]
    text = query_examples.INSIGHTS.read_text(encoding="utf-8")
    limits = text.split("## Read only\n")[1].split("\n## ")[0]
    for rule in ("Never run them", "Never use the `unmask` command", "Never pass `profile_name`"):
        assert rule in limits


@pytest.mark.parametrize(
    ("area", "real"), [("AWS CloudWatch", "By hand "), ("Azure Monitor", "None")]
)
def test_docs_do_not_claim_automatic_live_cloud_tests(area, real):
    text = (ROOT / "docs/testing.md").read_text(encoding="utf-8")
    row = next(line for line in text.splitlines() if line.startswith(f"| {area} "))
    _, _, simulated, throwaway, missing, _ = (cell.strip() for cell in row.split("|"))
    assert simulated and missing
    assert throwaway.startswith(real)
    if real == "None":
        assert throwaway == "None"
