import runpy
from datetime import date
from pathlib import Path

import pytest

SKILLS = Path(__file__).resolve().parent.parent / "skills"
flags = runpy.run_path(str(SKILLS / "feature-flags-architect/scripts/flag_debt_scanner.py"))
chaos = runpy.run_path(str(SKILLS / "chaos-engineering/scripts/blast_radius_calculator.py"))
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
