import json
import runpy
import subprocess
import sys
from datetime import date
from pathlib import Path

import pytest

SKILLS = Path(__file__).resolve().parent.parent / "skills"
flags = runpy.run_path(str(SKILLS / "feature-flags-architect/scripts/flag_debt_scanner.py"))
chaos = runpy.run_path(str(SKILLS / "chaos-engineering/scripts/blast_radius_calculator.py"))
SLO = SKILLS / "slo-architect/scripts/error_budget_calculator.py"
TOKENS = SKILLS / "llm-cost-optimizer/scripts/token_cost_calculator.py"
RISK = SKILLS / "code-review-security-report/scripts/risk_score_aggregator.py"
LEVELS = SKILLS / "kubernetes-operator/scripts/capability_level_classifier.py"
slo, tokens, risk = (runpy.run_path(str(path)) for path in (SLO, TOKENS, RISK))
AS_OF = date(2026, 8, 1)
OLD, NEW = "2026-01-01", "2026-07-20"


@pytest.mark.parametrize(
    ("flag", "expected"),
    [
        ({"type": "release", "created_date": OLD, "evaluation_count_last_30d": 0}, "DEBT"),
        ({"type": "experiment", "created_date": OLD, "evaluation_count_last_30d": 0}, "DEBT"),
        ({"type": "release", "created_date": NEW, "evaluation_count_last_30d": 0}, "OK"),
        ({"type": "release", "created_date": OLD, "evaluation_count_last_30d": 5}, "OK"),
        ({"type": "release", "created_date": OLD}, "OK"),
        ({"type": "ops", "created_date": OLD, "evaluation_count_last_30d": 0}, "OK"),
        ({"type": "permission", "evaluation_count_last_30d": 0}, "OK"),
        ({"type": "release", "fully_rolled_out_date": NEW}, "OK"),
        ({"type": "release", "fully_rolled_out_date": OLD}, "DEBT"),
        ({"type": "experiment", "fully_rolled_out_date": NEW}, "DEBT"),
        ({"type": "other", "evaluation_count_last_30d": 0}, "DEBT"),
        ({"type": "other"}, "UNKNOWN"),
    ],
)
def test_flag_debt(flag, expected):
    assert flags["classify"](flag, AS_OF)[0] == expected


@pytest.mark.parametrize(
    ("observed", "lower_is_better", "abort"),
    [
        (90, False, True),
        (110, False, False),
        (110, True, True),
        (90, True, False),
        (101, True, False),
    ],
)
def test_chaos_abort_direction(observed, lower_is_better, abort):
    assert chaos["check_deviation"](100, observed, 5, lower_is_better) is abort


def run(script, *arguments):
    command = [sys.executable, str(script), *map(str, arguments)]
    return subprocess.run(command, capture_output=True, text=True, timeout=60, check=False)


# --- error budget


def test_error_budget():
    budget = slo["compute_budget"](99.9, 30, 1_000_000)
    assert budget["budget_minutes"] == pytest.approx(43.2)
    assert budget["budget_failed_requests"] == pytest.approx(30_000)
    assert "total_requests" not in slo["compute_budget"](99.9, 30, None)


@pytest.mark.parametrize(("target", "days"), [(0, 30), (100, 30), (-1, 30), (99.9, 0), (99.9, -1)])
def test_impossible_slo_is_refused(target, days):
    with pytest.raises(ValueError, match="must be"):
        slo["compute_budget"](target, days, None)


@pytest.mark.parametrize(
    ("hours", "consumed", "rate"), [(1, 0.02, 14.4), (6, 0.05, 6), (72, 0.1, 1)]
)
def test_burn_rates_match_the_sre_workbook(hours, consumed, rate):
    assert slo["burn_rate_for_consumption"](hours, consumed, 30) == pytest.approx(rate)


def test_error_budget_report():
    result = run(SLO, "--target", 99.9)
    assert result.returncode == 0
    assert "43.20 minutes" in result.stdout
    assert "14.40x" in result.stdout and "1.4400%" in result.stdout
    assert "6.00x" in result.stdout and "0.6000%" in result.stdout


@pytest.mark.parametrize("option", ["--fast-window-hours", "--slow-window-hours"])
@pytest.mark.parametrize("hours", [0, -1])
def test_alert_window_must_be_positive(option, hours):
    result = run(SLO, "--target", 99.9, f"{option}={hours}")
    assert result.returncode == 1
    assert result.stderr.strip() == "Error: alert windows must be positive"
    assert result.stdout == ""


# --- token cost


def test_token_cost():
    with_cache, without = tokens["compute_cost"](5000, 800, 4000, 3.0, 15.0, 0.3)
    assert with_cache == pytest.approx(0.0162)
    assert without == pytest.approx(0.027)


def test_token_cost_without_caching_is_the_same():
    with_cache, without = tokens["compute_cost"](5000, 800, 0, 3.0, 15.0, 0)
    assert with_cache == without


TOKEN_OPTIONS = ("--input-tokens", 5000, "--output-tokens", 800, "--input-price-per-1m", 3)
TOKEN_OPTIONS += ("--output-price-per-1m", 15)


@pytest.mark.parametrize(
    ("extra", "expected"),
    [
        (("--cached-tokens", 10), "--cached-input-price-per-1m is required"),
        (("--cached-tokens", 6000, "--cached-input-price-per-1m", 0.3), "cannot exceed"),
    ],
)
def test_bad_token_options_are_refused(extra, expected):
    result = run(TOKENS, *TOKEN_OPTIONS, *extra)
    assert result.returncode == 1 and expected in result.stderr


def test_token_report():
    cache = ("--cached-tokens", 4000, "--cached-input-price-per-1m", 0.3)
    result = run(TOKENS, *TOKEN_OPTIONS, *cache, "--requests-per-day", 10_000)
    assert result.returncode == 0
    assert "(40.0%)" in result.stdout
    assert "$162.00" in result.stdout and "$4,860.00" in result.stdout


# --- risk score


@pytest.mark.parametrize(
    ("records", "score"),
    [
        ([], 0),
        ([{"severity": "critical", "confidence": "confirmed", "count": 1}], 3.2),
        ([{"severity": "critical", "confidence": "not-auditable", "count": 1}], 1.7),
        ([{"severity": "info", "confidence": "confirmed", "count": 99}], 0),
        ([{"severity": "critical", "confidence": "confirmed", "count": 99}], 10),
        ([{"severity": "low", "confidence": "confirmed", "count": 9}], 3),
    ],
)
def test_risk_score(records, score):
    assert risk["aggregate"](records)[0] == score


@pytest.mark.parametrize(
    "record", [{"severity": "huge"}, {"severity": "low", "confidence": "maybe"}]
)
def test_unknown_risk_values_are_refused(record):
    with pytest.raises(ValueError, match="unknown"):
        risk["record_weight"](record)


def test_risk_report_is_ordered_by_weight(tmp_path):
    path = tmp_path / "findings.json"
    records = [
        {"severity": "low", "confidence": "confirmed", "count": 2, "label": "minor"},
        {"severity": "critical", "confidence": "confirmed", "count": 1, "label": "major"},
    ]
    path.write_text(json.dumps(records), encoding="utf-8")
    result = run(RISK, path)
    assert result.returncode == 0
    assert result.stdout.index("major") < result.stdout.index("minor")
    assert "3 total findings across 2 buckets" in result.stdout
    path.write_text("{", encoding="utf-8")
    assert run(RISK, path).returncode == 1


# --- operator capability level

LEVEL_3 = ("--backup-restore", "--failure-recovery", "--storage-lifecycle")
LEVEL_4 = ("--metrics", "--alerts", "--log-processing")
LEVEL_5 = ("--auto-scaling", "--auto-healing", "--auto-tuning")


@pytest.mark.parametrize(
    ("flags", "level"),
    [
        ((), 1),
        (("--seamless-upgrades",), 2),
        (("--seamless-upgrades", *LEVEL_3), 3),
        (("--seamless-upgrades", *LEVEL_3[:2]), 2),
        (("--seamless-upgrades", *LEVEL_3, *LEVEL_4), 4),
        (("--seamless-upgrades", *LEVEL_3, *LEVEL_4, *LEVEL_5), 5),
        # Levels are cumulative: a higher one does not count without those below it.
        ((*LEVEL_3, *LEVEL_4, *LEVEL_5), 1),
        (("--seamless-upgrades", *LEVEL_4), 2),
    ],
)
def test_capability_level(flags, level):
    result = run(LEVELS, *flags)
    assert result.returncode == 0
    assert f"Result: Level {level} - " in result.stdout
    assert (f"To reach Level {level + 1} " in result.stdout) == (level < 5)
