#!/usr/bin/env python3
"""Security finding risk-score aggregator.

Stdlib only. Reads a JSON array of finding-count records and computes a
deterministic 0-10 risk score plus a fix-priority ordering, instead of
eyeballing severity counts into a score.

Expected input JSON, one object per (severity, confidence) bucket:
  [
    {"severity": "critical", "confidence": "confirmed", "count": 2, "label": "hardcoded DB credentials"},
    {"severity": "high", "confidence": "probable", "count": 5, "label": "missing rate limiting"},
    ...
  ]
"severity" in: critical | high | medium | low | info
"confidence" in: confirmed | probable | not-auditable

Usage:
  python risk_score_aggregator.py findings.json
"""

import argparse
import json
import math
import sys

SEVERITY_WEIGHT = {"critical": 10, "high": 6, "medium": 3, "low": 1, "info": 0}
CONFIDENCE_MULTIPLIER = {"confirmed": 1.0, "probable": 0.6, "not-auditable": 0.3}


def record_weight(record: dict) -> float:
    severity = record.get("severity", "info")
    confidence = record.get("confidence", "probable")
    count = record.get("count", 1)

    if severity not in SEVERITY_WEIGHT:
        raise ValueError(f"unknown severity '{severity}' (expected one of {list(SEVERITY_WEIGHT)})")
    if confidence not in CONFIDENCE_MULTIPLIER:
        raise ValueError(f"unknown confidence '{confidence}' (expected one of {list(CONFIDENCE_MULTIPLIER)})")

    return SEVERITY_WEIGHT[severity] * CONFIDENCE_MULTIPLIER[confidence] * count


def aggregate(records: list):
    weighted_sum = sum(record_weight(r) for r in records)
    # Square-root dampening: repeated findings of the same severity still raise the
    # score, but with diminishing marginal impact rather than scaling linearly -
    # ten low-severity findings shouldn't outscore one confirmed critical.
    score = min(10.0, math.sqrt(weighted_sum))
    return round(score, 1), weighted_sum


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("input", help="Path to JSON file of finding-count records")
    args = parser.parse_args()

    try:
        with open(args.input, "r", encoding="utf-8") as f:
            records = json.load(f)
    except (OSError, json.JSONDecodeError) as e:
        print(f"Error reading {args.input}: {e}", file=sys.stderr)
        sys.exit(1)

    try:
        ranked = sorted(records, key=record_weight, reverse=True)
        score, weighted_sum = aggregate(records)
    except ValueError as e:
        print(f"Error: {e}", file=sys.stderr)
        sys.exit(1)

    print(f"Overall risk score: {score:.1f} / 10  (raw weighted sum: {weighted_sum:.1f})")
    print()
    print("Fix priority (highest weighted contribution first):")
    print(f"{'#':<3} {'Severity':<10} {'Confidence':<14} {'Count':<6} {'Weight':<8} Label")
    print("-" * 90)
    for i, r in enumerate(ranked, 1):
        w = record_weight(r)
        print(f"{i:<3} {r.get('severity', '?'):<10} {r.get('confidence', '?'):<14} "
              f"{r.get('count', 1):<6} {w:<8.1f} {r.get('label', '')}")

    total_findings = sum(r.get("count", 1) for r in records)
    print("-" * 90)
    print(f"{total_findings} total findings across {len(records)} buckets")


if __name__ == "__main__":
    main()
