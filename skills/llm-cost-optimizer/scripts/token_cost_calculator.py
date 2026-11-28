"""LLM API token cost calculator, with prompt-caching savings comparison.

Pass current per-1M-token prices from the provider's pricing page.

Usage:
  python token_cost_calculator.py \
      --input-tokens 5000 --output-tokens 800 --cached-tokens 4000 \
      --input-price-per-1m 3.00 --output-price-per-1m 15.00 \
      --cached-input-price-per-1m 0.30 \
      --requests-per-day 10000
"""

import argparse
import sys


def compute_cost(
    input_tokens, output_tokens, cached_tokens, input_price, output_price, cached_price
):
    if cached_tokens > input_tokens:
        raise ValueError("cached-tokens cannot exceed input-tokens")

    uncached_input_tokens = input_tokens - cached_tokens

    cost_with_caching = (
        (uncached_input_tokens / 1_000_000) * input_price
        + (cached_tokens / 1_000_000) * cached_price
        + (output_tokens / 1_000_000) * output_price
    )
    cost_without_caching = (input_tokens / 1_000_000) * input_price + (
        output_tokens / 1_000_000
    ) * output_price

    return cost_with_caching, cost_without_caching


def main():
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument(
        "--input-tokens", type=float, required=True, help="Total input tokens per request"
    )
    parser.add_argument(
        "--output-tokens", type=float, required=True, help="Total output tokens per request"
    )
    parser.add_argument(
        "--cached-tokens",
        type=float,
        default=0,
        help="Of the input tokens, how many are served from prompt cache (default: 0)",
    )
    parser.add_argument(
        "--input-price-per-1m",
        type=float,
        required=True,
        help="Price per 1M uncached input tokens (current provider pricing)",
    )
    parser.add_argument(
        "--output-price-per-1m",
        type=float,
        required=True,
        help="Price per 1M output tokens (current provider pricing)",
    )
    parser.add_argument(
        "--cached-input-price-per-1m",
        type=float,
        default=None,
        help="Price per 1M cached input tokens (current provider pricing; required if --cached-tokens > 0)",
    )
    parser.add_argument(
        "--requests-per-day",
        type=float,
        default=None,
        help="Optional: project daily/monthly cost at this request volume",
    )
    args = parser.parse_args()

    if args.cached_tokens > 0 and args.cached_input_price_per_1m is None:
        print(
            "Error: --cached-input-price-per-1m is required when --cached-tokens > 0",
            file=sys.stderr,
        )
        sys.exit(1)

    cached_price = args.cached_input_price_per_1m or 0

    try:
        cost_with_caching, cost_without_caching = compute_cost(
            args.input_tokens,
            args.output_tokens,
            args.cached_tokens,
            args.input_price_per_1m,
            args.output_price_per_1m,
            cached_price,
        )
    except ValueError as e:
        print(f"Error: {e}", file=sys.stderr)
        sys.exit(1)

    savings = cost_without_caching - cost_with_caching
    savings_pct = (savings / cost_without_caching * 100) if cost_without_caching else 0

    print(
        f"Per request: {args.input_tokens:.0f} input tokens ({args.cached_tokens:.0f} cached), {args.output_tokens:.0f} output tokens"
    )
    print(f"  Cost without caching: ${cost_without_caching:.6f}")
    print(f"  Cost with caching:    ${cost_with_caching:.6f}")
    print(f"  Savings from caching: ${savings:.6f} ({savings_pct:.1f}%)")

    if args.requests_per_day:
        daily_with = cost_with_caching * args.requests_per_day
        daily_without = cost_without_caching * args.requests_per_day
        print()
        print(f"At {args.requests_per_day:,.0f} requests/day:")
        print(f"  Daily cost without caching:  ${daily_without:,.2f}")
        print(f"  Daily cost with caching:     ${daily_with:,.2f}")
        print(f"  Monthly cost without caching (x30): ${daily_without * 30:,.2f}")
        print(f"  Monthly cost with caching (x30):    ${daily_with * 30:,.2f}")


if __name__ == "__main__":
    main()
