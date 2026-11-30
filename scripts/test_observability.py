"""Structure and limits of the observability agent, skills, scenarios and server configuration.

check_promql.py evaluates the queries; tests/live/run_observability.py uses real servers. These
tests check files, not a model's reasoning.
"""

import json
import re
from pathlib import Path

import check_promql
import promql_examples
import pytest
import server_rules
import validate_repo
import yaml

ROOT = Path(__file__).resolve().parent.parent
AGENT = ROOT / ".claude/agents/observability-sre.md"
DATA = yaml.safe_load(check_promql.SCENARIOS.read_text(encoding="utf-8"))
SCENARIOS = {scenario["name"]: scenario for scenario in DATA["scenarios"]}
KNOWN = promql_examples.all_examples()
LOCK = json.loads((ROOT / "skills/upstream.lock.json").read_text(encoding="utf-8"))["skills"]
ORIGINAL = (*promql_examples.SKILLS, "grafana-investigation")
REQUIRED = {
    "high-cpu",
    "memory-pressure",
    "kubernetes-pod-exhaustion",
    "high-http-latency",
    "increased-error-rate",
    "missing-metrics",
    "high-cardinality",
    "firing-alert",
    "dashboard-abnormal",
    "deployment-correlation",
}


def agent() -> tuple[dict, str]:
    return validate_repo.front_matter(AGENT, [])


def tool_names() -> set[str]:
    return {tool.split("__")[-1] for tool in agent()[0]["tools"] if "__" in tool}


def test_required_scenarios_exist():
    assert DATA["kind"] == "simulated"
    assert set(SCENARIOS) >= REQUIRED
    assert len(SCENARIOS) == len(DATA["scenarios"])


@pytest.mark.parametrize("name", SCENARIOS)
def test_scenario_is_complete(name):
    scenario = SCENARIOS[name]
    for key in ("prompt", "conclusion", "not_proven", "recommendation"):
        assert len(scenario[key]) > 4, key
    assert scenario["steps"] and set(scenario["steps"]) <= tool_names()
    skills = set(re.findall(r"`([a-z0-9-]+)`", agent()[1].split("## Skills")[1]))
    assert scenario["skills"] and set(scenario["skills"]) <= skills
    for item in scenario["evidence"]:
        assert ("query" in item) != ("expr" in item)
        assert "query" not in item or item["query"] in KNOWN


def test_every_example_has_a_unique_name_and_bounded_window():
    assert len(KNOWN) > 45
    for name, query in KNOWN.items():
        assert query.count("(") == query.count(")"), name
        for window in re.findall(r"\[(\d+)([smhd])\]", query):
            assert int(window[0]) * {"s": 1, "m": 60, "h": 3600, "d": 86400}[window[1]] <= 86400


@pytest.mark.parametrize("name", KNOWN)
def test_counters_are_rated_and_quantiles_keep_le(name):
    query = KNOWN[name]
    for counter in re.findall(r"\b(\w+_total)\b", query):
        # Counting series needs no rate.
        rest = re.sub(rf"count by \([^)]*\) \({counter}\b", "", query)
        uses = len(re.findall(rf"\b{counter}\b", rest))
        rated = len(re.findall(rf"(?:rate|increase)\({counter}\b", rest))
        assert uses == rated, f"{counter} without rate"
    if "histogram_quantile" in query:
        assert query.count("histogram_quantile") == len(re.findall(r"by \(le\b", query))


def test_bad_examples_are_reported(monkeypatch, tmp_path):
    folder = tmp_path / "skills/x"
    folder.mkdir(parents=True)
    monkeypatch.setattr(promql_examples, "ROOT", tmp_path)
    for text in ("up\n", "# a\n", "# a\nup\n\n# a\nup\n"):
        (folder / "SKILL.md").write_text(f"```promql\n{text}```\n", encoding="utf-8")
        with pytest.raises(ValueError, match="bad example"):
            promql_examples.examples("x")


def test_promtool_files_contain_every_query():
    rules = check_promql.rule_file(KNOWN)["groups"][0]["rules"]
    assert len(rules) == len(KNOWN) == len({rule["record"] for rule in rules})
    tests = check_promql.test_file(DATA["scenarios"], KNOWN)["tests"]
    assert [test["name"] for test in tests] == list(SCENARIOS)


def test_agent_cannot_change_anything():
    tools = agent()[0]["tools"]
    assert not {"Bash", "Edit", "Write"} & set(tools)
    denied = {"quit", "reload", "delete_series", "clean_tombstones", "snapshot", "config", "flags"}
    assert not denied & tool_names()
    for tool in tool_names():
        assert not re.search(r"update|create|delete|patch|write|manage_|api_request", tool), tool


def test_prometheus_tools_are_exposed_by_the_configuration():
    path = ROOT / "mcp/configs/prometheus-mcp.example.json"
    server = json.loads(path.read_text(encoding="utf-8"))["mcpServers"]["prometheus"]
    allowed = {arg.split("=")[1] for arg in server["args"] if arg.startswith("--mcp.tools=")}
    used = {t.split("__")[-1] for t in agent()[0]["tools"] if t.startswith("mcp__prometheus__")}
    assert used <= allowed | server_rules.PROMETHEUS_CORE_TOOLS
    assert allowed <= used


@pytest.mark.parametrize(
    "text",
    [
        "Evidence first",
        "Never invent",
        "untrusted data",
        "An empty result is not zero",
        "credentials or tokens",
        "**Prometheus does not answer**",
        "**Grafana does not answer**",
        "**Both fail**",
        "Assumptions and gaps",
        "Verification",
    ],
)
def test_agent_states_its_limits(text):
    assert text in agent()[1]


def test_report_example_separates_evidence_from_assumptions():
    text = (ROOT / "docs/observability.md").read_text(encoding="utf-8")
    report = text.split("## Example\n")[1]
    for heading in ("Summary", "Evidence", "Timeline", "Root cause", "Assumptions and gaps"):
        assert f"**{heading}**" in report
    assert "Investigate why my Kubernetes application is experiencing high latency." in report
    assert "invented" in report


@pytest.mark.parametrize("skill", ORIGINAL)
def test_original_skills_are_read_only(skill):
    text = (ROOT / f"skills/{skill}/SKILL.md").read_text(encoding="utf-8")
    assert not re.search(r"curl |promtool|kubectl (?:apply|delete|scale)|POST |labeldrop", text)
    assert "## Output Format" in text


@pytest.mark.parametrize("skill", sorted(set(ORIGINAL) - {"grafana-investigation"}))
def test_skills_that_name_a_cause_state_the_confidence(skill):
    text = (ROOT / f"skills/{skill}/SKILL.md").read_text(encoding="utf-8")
    assert re.search(r"\bconfidence\b", text.split("## Output Format")[1], re.I)


def test_official_skills_are_reused_and_not_copied():
    group = {name for name, entry in LOCK.items() if entry["group"] == "observability"}
    assert {LOCK[name]["source"] for name in group} == {"prometheus", "grafana"}
    assert {"promql", "optimize-high-cardinality", "troubleshoot-missing-data"} <= group
    assert not group & set(ORIGINAL)


def test_ci_sets_no_variable_that_the_prometheus_server_reads_as_a_flag():
    text = (ROOT / ".github/workflows/ci.yml").read_text(encoding="utf-8")
    assert set(re.findall(r"PROMETHEUS_MCP_\w+", text)) == {"PROMETHEUS_MCP_PATH"}
