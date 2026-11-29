"""Check the PromQL of the observability skills with promtool, and run the scenarios on it.

  python scripts/check_promql.py              uses a pinned Prometheus image, needs Docker
  PROMTOOL=/path/to/promtool python scripts/check_promql.py

Every example must parse. Every query of a scenario is evaluated by Prometheus's own engine on
invented series and must give the expected values. No Prometheus server is contacted.
"""

from __future__ import annotations

import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

import promql_examples
import yaml

ROOT = Path(__file__).resolve().parent.parent
SCENARIOS = ROOT / "tests/observability/scenarios.yaml"
IMAGE = "prom/prometheus@sha256:e04987641b57704f408e31f6373ba4138ecf27cb4a165d24aabb6c38fddd0f06"


def expression(evidence: dict, known: dict[str, str]) -> str:
    return known[evidence["query"]] if "query" in evidence else evidence["expr"]


def rounded(evidence: dict, known: dict[str, str]) -> str:
    """Rounding hides floating point noise. It also drops metric names, so keep those queries."""
    query = expression(evidence, known)
    named = any(not labels.startswith("{") for labels in evidence["samples"])
    return query if named or not evidence["samples"] else f"round({query}, 0.0001)"


def rule_file(known: dict[str, str]) -> dict:
    rules = [
        {"record": "check:" + re.sub(r"\W", "_", name), "expr": query}
        for name, query in known.items()
    ]
    return {"groups": [{"name": "examples", "rules": rules}]}


def test_file(scenarios: list[dict], known: dict[str, str]) -> dict:
    tests = []
    for scenario in scenarios:
        checks = [
            {
                "expr": rounded(item, known),
                "eval_time": item.get("at", scenario.get("at", "30m")),
                "exp_samples": [
                    {"labels": labels, "value": value} for labels, value in item["samples"].items()
                ],
            }
            for item in scenario["evidence"]
        ]
        series = [{"series": name, "values": v} for name, v in scenario["series"].items()]
        tests.append(
            {
                "name": scenario["name"],
                "interval": scenario.get("interval", "1m"),
                "input_series": series,
                "promql_expr_test": checks,
            }
        )
    return {"rule_files": [], "evaluation_interval": "1m", "tests": tests}


def promtool(folder: Path, *args: str) -> subprocess.CompletedProcess[str]:
    local = os.environ.get("PROMTOOL")
    if local:
        command = [local, *args]
    else:
        mount = f"type=bind,source={folder},target=/work,readonly"
        command = ["docker", "run", "--rm", "--network", "none", "--mount", mount, "-w", "/work"]
        command += ["--entrypoint", "promtool", IMAGE, *args]
    return subprocess.run(  # noqa: S603
        command, cwd=folder, capture_output=True, encoding="utf-8", timeout=300, check=False
    )


def main() -> int:
    known = promql_examples.all_examples()
    scenarios = yaml.safe_load(SCENARIOS.read_text(encoding="utf-8"))["scenarios"]
    with tempfile.TemporaryDirectory() as temporary:
        folder = Path(temporary)
        folder.chmod(0o755)
        (folder / "rules.yml").write_text(yaml.safe_dump(rule_file(known)), encoding="utf-8")
        (folder / "tests.yml").write_text(
            yaml.safe_dump(test_file(scenarios, known), sort_keys=False), encoding="utf-8"
        )
        for args in (("check", "rules", "rules.yml"), ("test", "rules", "tests.yml")):
            result = promtool(folder, *args)
            if result.returncode:
                print(result.stdout + result.stderr, file=sys.stderr)
                return 1
    count = sum(len(scenario["evidence"]) for scenario in scenarios)
    print(f"{len(known)} examples parse; {len(scenarios)} scenarios, {count} results as expected.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
