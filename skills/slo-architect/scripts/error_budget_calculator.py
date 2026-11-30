"""Error budget and multi-window burn-rate alert threshold calculator.

Computes:
  1. The error budget for a given SLO target and window, in both
     percentage and absolute time/event terms.
  2. Burn-rate multipliers and alert thresholds for a fast-burn (page)
     and slow-burn (ticket) window pair, following the standard
     Google SRE workbook multi-window, multi-burn-rate pattern.

Usage:
  python error_budget_calculator.py --target 99.9 --window-days 30
  python error_budget_calculator.py --target 99.95 --window-days 30 \
      --requests-per-day 1000000
"""

import argparse
import sys


def compute_budget(target_pct: float, window_days: float, requests_per_day: float | None):
    if not (0 < target_pct < 100):
        raise ValueError("target must be between 0 and 100 (exclusive)")
    if window_days <= 0:
        raise ValueError("window-days must be positive")

    allowed_failure_fraction = 1 - (target_pct / 100)
    window_minutes = window_days * 24 * 60
    budget_minutes = allowed_failure_fraction * window_minutes

    result = {
        "target_pct": target_pct,
        "window_days": window_days,
        "allowed_failure_fraction": allowed_failure_fraction,
        "budget_minutes": budget_minutes,
    }

    if requests_per_day:
        total_requests = requests_per_day * window_days
        budget_failed_requests = allowed_failure_fraction * total_requests
        result["total_requests"] = total_requests
        result["budget_failed_requests"] = budget_failed_requests

    return result


def burn_rate_for_consumption(window_hours: float, consume_fraction: float, slo_window_days: float):
    """Burn-rate multiplier such that `consume_fraction` of the total SLO
    budget would be consumed if the error rate held steady for `window_hours`.

    burn_rate = consume_fraction * (slo_window_hours / window_hours)
    """
    if window_hours <= 0:
        raise ValueError("alert windows must be positive")
    slo_window_hours = slo_window_days * 24
    return consume_fraction * (slo_window_hours / window_hours)


def print_report(budget, fast_window_hours, fast_consume_pct, slow_window_hours, slow_consume_pct):
    fast_burn = burn_rate_for_consumption(
        fast_window_hours, fast_consume_pct / 100, budget["window_days"]
    )
    slow_burn = burn_rate_for_consumption(
        slow_window_hours, slow_consume_pct / 100, budget["window_days"]
    )

    print(f"SLO target: {budget['target_pct']}% over {budget['window_days']}-day window")
    print(f"Allowed failure fraction: {budget['allowed_failure_fraction']:.6f}")
    print(f"Error budget: {budget['budget_minutes']:.2f} minutes over the window")

    if "total_requests" in budget:
        print(f"Total requests in window: {budget['total_requests']:,.0f}")
        print(f"Error budget: {budget['budget_failed_requests']:,.1f} failed requests")

    print()
    print("Multi-window burn-rate alert thresholds")
    print(
        "(fires when the error rate over the window exceeds burn_rate * allowed_failure_fraction)"
    )
    print()

    fast_threshold = fast_burn * budget["allowed_failure_fraction"]
    print(
        f"  FAST BURN (page): {fast_window_hours}h window, burns {fast_consume_pct}% of budget if sustained"
    )
    print(f"    burn-rate multiplier: {fast_burn:.2f}x")
    print(f"    error-rate alert threshold: {fast_threshold * 100:.4f}%")

    slow_threshold = slow_burn * budget["allowed_failure_fraction"]
    print(
        f"  SLOW BURN (ticket): {slow_window_hours}h window, burns {slow_consume_pct}% of budget if sustained"
    )
    print(f"    burn-rate multiplier: {slow_burn:.2f}x")
    print(f"    error-rate alert threshold: {slow_threshold * 100:.4f}%")

    print()
    print("Reminder: require BOTH the long-window and a short-window confirmation")
    print("(e.g. 1h and 5m matching the fast-burn threshold) before paging, to avoid")
    print("false pages on brief blips.")


def main():
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument(
        "--target", type=float, required=True, help="SLO target percentage, e.g. 99.9"
    )
    parser.add_argument(
        "--window-days", type=float, default=30, help="SLO rolling window in days (default: 30)"
    )
    parser.add_argument(
        "--requests-per-day",
        type=float,
        default=None,
        help="Optional: average requests/day for count-based budget",
    )
    parser.add_argument(
        "--fast-window-hours",
        type=float,
        default=1,
        help="Fast-burn (page) window in hours (default: 1)",
    )
    parser.add_argument(
        "--fast-consume-pct",
        type=float,
        default=2,
        help="Budget %% consumed by fast-burn threshold (default: 2)",
    )
    parser.add_argument(
        "--slow-window-hours",
        type=float,
        default=6,
        help="Slow-burn (ticket) window in hours (default: 6)",
    )
    parser.add_argument(
        "--slow-consume-pct",
        type=float,
        default=5,
        help="Budget %% consumed by slow-burn threshold (default: 5)",
    )
    args = parser.parse_args()

    try:
        budget = compute_budget(args.target, args.window_days, args.requests_per_day)
        print_report(
            budget,
            args.fast_window_hours,
            args.fast_consume_pct,
            args.slow_window_hours,
            args.slow_consume_pct,
        )
    except ValueError as e:
        print(f"Error: {e}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
