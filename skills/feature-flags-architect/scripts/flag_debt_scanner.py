"""Feature flag debt scanner.

Reads a JSON array of flag records and classifies each as
OK or DEBT based on type-specific staleness rules. Does not talk to any
flag provider API directly - export flags to JSON first (most providers
have a list/export endpoint or CLI), then run this against the export.

Expected input JSON, one object per flag:
  [
    {
      "name": "new-checkout-flow",
      "type": "release",          // release | ops | experiment | permission
      "created_date": "2026-05-01",
      "fully_rolled_out_date": "2026-05-20",  // null if not yet
      "evaluation_count_last_30d": 48213
    },
    ...
  ]

Usage:
  python flag_debt_scanner.py flags.json
  python flag_debt_scanner.py flags.json --as-of 2026-08-01
"""

import argparse
import json
import sys
from datetime import date, datetime

# Days after full rollout before a release flag is debt.
RELEASE_GRACE_DAYS = 14
EVALUATION_WINDOW_DAYS = 30

# Flag types that are long-lived by design and exempt from staleness debt.
EXEMPT_TYPES = {"ops", "permission"}


def parse_date(s):
    if not s:
        return None
    return datetime.strptime(s, "%Y-%m-%d").date()


def is_unused(flag: dict, as_of: date) -> bool:
    if flag.get("evaluation_count_last_30d") != 0:
        return False
    # A flag newer than the evaluation window may not have shipped yet.
    created = parse_date(flag.get("created_date"))
    return created is None or (as_of - created).days >= EVALUATION_WINDOW_DAYS


def classify(flag: dict, as_of: date):
    flag_type = flag.get("type", "unknown")
    rolled_out = parse_date(flag.get("fully_rolled_out_date"))

    if flag_type in EXEMPT_TYPES:
        return "OK", f"{flag_type} flag, long-lived by design"

    if flag_type == "experiment" and rolled_out:
        return "DEBT", "experiment concluded - remove immediately regardless of win/loss"

    if flag_type == "release" and rolled_out:
        age = (as_of - rolled_out).days
        if age >= RELEASE_GRACE_DAYS:
            return (
                "DEBT",
                f"fully rolled out {age}d ago, past the {RELEASE_GRACE_DAYS}d grace period - remove the flag",
            )

    if is_unused(flag, as_of):
        return "DEBT", "zero evaluations in the last 30 days - likely dead code path or forgotten"

    if flag_type == "release":
        if rolled_out is None:
            return "OK", "release flag still ramping, not yet fully rolled out"
        return "OK", f"fully rolled out {age}d ago, within grace period"

    if flag_type == "experiment":
        return "OK", "experiment still running"

    return "UNKNOWN", f"unrecognized type '{flag_type}' - classify manually"


def main():
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("input", help="Path to JSON file of flag records")
    parser.add_argument("--as-of", default=None, help="Reference date YYYY-MM-DD (default: today)")
    args = parser.parse_args()

    as_of = parse_date(args.as_of) if args.as_of else date.today()

    try:
        with open(args.input, encoding="utf-8") as f:
            flags = json.load(f)
    except (OSError, json.JSONDecodeError) as e:
        print(f"Error reading {args.input}: {e}", file=sys.stderr)
        sys.exit(1)

    debt_count = 0
    print(f"Flag debt scan as of {as_of.isoformat()}")
    print(f"{'Flag':<30} {'Type':<12} {'Status':<8} Reason")
    print("-" * 100)

    for flag in flags:
        status, reason = classify(flag, as_of)
        if status == "DEBT":
            debt_count += 1
        print(
            f"{flag.get('name', '<unnamed>'):<30} {flag.get('type', '?'):<12} {status:<8} {reason}"
        )

    print("-" * 100)
    print(f"{len(flags)} flags scanned, {debt_count} flagged as debt")
    sys.exit(1 if debt_count else 0)


if __name__ == "__main__":
    main()
