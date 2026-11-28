"""Blast-radius scoping and steady-state deviation checker for chaos experiments.

Two functions:
  1. Scope a target count from a fleet size and desired blast-radius
     percentage, and warn if a first-run experiment requests too large
     a radius.
  2. Compare an observed metric against a steady-state baseline and
     report the percentage deviation against a stated abort threshold.

Usage:
  python blast_radius_calculator.py scope --fleet-size 200 --radius-pct 5
  python blast_radius_calculator.py deviation --baseline 99.95 --observed 98.2 --abort-threshold-pct 3
"""

import argparse
import sys

FIRST_RUN_RADIUS_WARNING_PCT = 10.0


def scope_blast_radius(fleet_size: int, radius_pct: float, first_run: bool):
    if fleet_size <= 0:
        raise ValueError("fleet-size must be positive")
    if not (0 < radius_pct <= 100):
        raise ValueError("radius-pct must be between 0 and 100")

    target_count = max(1, round(fleet_size * (radius_pct / 100)))

    print(f"Fleet size: {fleet_size}")
    print(f"Requested blast radius: {radius_pct}%")
    print(f"Target units for this experiment: {target_count} of {fleet_size}")

    if first_run and radius_pct > FIRST_RUN_RADIUS_WARNING_PCT:
        print()
        print(
            f"WARNING: {radius_pct}% exceeds the recommended {FIRST_RUN_RADIUS_WARNING_PCT}% "
            "ceiling for a first run of a new failure mode."
        )
        print(
            "Consider starting smaller (single unit or single AZ) and expanding only "
            "after the abort path is proven to work."
        )

    return target_count


def check_deviation(
    baseline: float, observed: float, abort_threshold_pct: float, lower_is_better: bool = False
):
    if baseline == 0:
        raise ValueError("baseline must be non-zero to compute a percentage deviation")

    deviation_pct = abs(observed - baseline) / abs(baseline) * 100
    worse = observed > baseline if lower_is_better else observed < baseline
    direction = "worse" if worse else "better or equal"

    print(f"Steady-state baseline: {baseline}")
    print(f"Observed during experiment: {observed}")
    print(f"Deviation: {deviation_pct:.2f}% ({direction} than baseline)")
    print(f"Abort threshold: {abort_threshold_pct}%")

    if deviation_pct >= abort_threshold_pct and worse:
        print()
        print("ABORT CRITERIA MET - deviation exceeds threshold and direction is degradation.")
        print("Execute the abort path now; investigate after the system has recovered.")
        return True

    print()
    print(
        "Within tolerance - steady state holds (or deviation is an improvement, not a degradation)."
    )
    return False


def main():
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    sub = parser.add_subparsers(dest="command", required=True)

    scope = sub.add_parser(
        "scope", help="Scope a blast radius from fleet size and target percentage"
    )
    scope.add_argument("--fleet-size", type=int, required=True)
    scope.add_argument("--radius-pct", type=float, required=True)
    scope.add_argument(
        "--first-run",
        action="store_true",
        help="Flag this as a first run of a new failure mode (enables the radius warning)",
    )

    deviation = sub.add_parser(
        "deviation", help="Check observed metric against steady-state baseline"
    )
    deviation.add_argument(
        "--baseline", type=float, required=True, help="Steady-state baseline value"
    )
    deviation.add_argument(
        "--observed", type=float, required=True, help="Observed value during the experiment"
    )
    deviation.add_argument(
        "--abort-threshold-pct",
        type=float,
        required=True,
        help="Deviation percentage that triggers abort",
    )
    deviation.add_argument(
        "--lower-is-better",
        action="store_true",
        help="Treat a rise as degradation (latency, error rate)",
    )

    args = parser.parse_args()

    try:
        if args.command == "scope":
            scope_blast_radius(args.fleet_size, args.radius_pct, args.first_run)
        elif args.command == "deviation":
            met = check_deviation(
                args.baseline, args.observed, args.abort_threshold_pct, args.lower_is_better
            )
            sys.exit(2 if met else 0)
    except ValueError as e:
        print(f"Error: {e}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
