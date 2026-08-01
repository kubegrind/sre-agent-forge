---
name: llm-cost-optimizer
description: Optimize LLM API costs — model selection, prompt caching, token budgets, and per-feature cost tracking. Use proactively whenever LLM costs come up, someone is designing an AI feature/endpoint, or a system prompt is large/all requests hit the same model/max_tokens is unset/there's no per-feature cost logging. Not for RAG pipeline design or prompt quality/effectiveness — this is specifically the cost architecture.
---

# LLM Cost Optimizer

Use this skill for the cost architecture of an LLM integration — model selection, caching, token budgets, spend visibility — as opposed to security review of the same code (code-review-security-llm) or prompt quality/RAG design (out of scope for this repo).

## When to Use
- Designing a new AI feature or LLM-backed endpoint
- LLM API spend is high or growing unpredictably
- Choosing which model to use for a given task
- A system prompt is large (several hundred+ tokens), all requests hit the same (likely largest) model, `max_tokens` is unset, or there's no per-feature cost logging — apply this proactively even without an explicit cost complaint

## When Not to Use
- Security review of the same LLM integration (prompt injection, excessive agency, output handling), use code-review-security-llm instead — pair both on any real LLM feature review
- General cloud infrastructure cost (compute/storage/network, not LLM API spend), use cloud-cost-optimization instead
- Improving prompt quality/effectiveness independent of cost, that's a different discipline than cost architecture

## Steps

1. **Match model to task tier, don't default everything to the largest model.** Classify calls by required capability: simple classification/extraction/formatting tasks often work fine on a small, cheap, fast model; complex reasoning, long-context synthesis, or high-stakes user-facing generation justify a larger model. Flag "every request hits the same (largest) model" as a finding by default — it's the single most common LLM cost bug.

2. **Set `max_tokens` explicitly on every call.** An unbounded or accidentally-large `max_tokens` doesn't just risk runaway output cost on one bad response — combined with a retry loop it multiplies. Set it to the actual expected output size plus reasonable headroom, not a large round number "to be safe."

3. **Apply prompt caching wherever the same prefix repeats across calls** — a large system prompt, few-shot examples, or a static document context reused across many requests is exactly what prompt caching is for (e.g. Anthropic's prompt caching, OpenAI's automatic caching). Check: does the system prompt exceed a few hundred tokens and get sent unchanged on every request? That's a caching opportunity being left on the table.

4. **Right-size the system prompt itself.** A bloated system prompt (accumulated instructions never pruned, redundant examples, verbose formatting rules) costs on every single call whether or not caching is in place — caching reduces the marginal cost but doesn't eliminate the base cost of an oversized prompt. Periodically audit for content that could be trimmed, moved to a tool/retrieval call (only fetched when needed), or deduplicated.

5. **Add per-feature cost logging before launch, not after spend is already a surprise.** At minimum: log model used, input/output token counts, and an attributable feature/endpoint tag per call, so cost can be broken down by feature rather than only as an undifferentiated total API bill. Without this, "AI spend is out of control" has no actionable next step.

6. **Guard against retry/loop multiplication.** Confirm retry logic has a max-attempt cap and backoff — an unbounded retry loop on a slow or erroring endpoint silently multiplies cost (and can look like a spend anomaly with no code change behind it). Same for any agentic/chained LLM call pattern — cap recursion/chain depth explicitly.

7. **Set usage caps and alerting**, not just after-the-fact cost dashboards: per-user/per-tenant rate limits on LLM-powered endpoints if abuse or runaway usage is plausible, and spend-based alerting (daily/weekly threshold) so a cost anomaly surfaces within hours, not at the end of a billing cycle.

## Scripts
- `scripts/token_cost_calculator.py` (stdlib only) — computes per-request and projected daily/monthly cost with and without prompt caching, given current provider pricing (pricing is passed as an argument, not hardcoded, since it changes). Example: `python scripts/token_cost_calculator.py --input-tokens 5000 --output-tokens 800 --cached-tokens 4000 --input-price-per-1m 3.00 --output-price-per-1m 15.00 --cached-input-price-per-1m 0.30 --requests-per-day 10000`

## Reference Material
- Provider prompt-caching docs (Anthropic, OpenAI) — cache eligibility rules and TTL behavior differ by provider, check current specifics before assuming a caching strategy transfers directly
- Composes with code-review-security-llm — LLM10 (Unbounded Consumption) in that skill covers the security angle of the same missing-timeout/missing-cap issues this skill covers from the cost angle; review both together on a real feature

## Notes
- "All requests hit the same model" and "no per-feature cost logging" are the two highest-signal red flags to check for proactively, even without an explicit complaint — apply this skill whenever an AI feature is being designed, not only when spend is already a problem.
- Don't recommend switching to a cheaper model purely on cost without confirming it meets the task's quality bar — a cheaper model that produces worse output the team then has to fix by hand isn't actually cheaper.
- Prompt caching has provider-specific minimum prefix lengths and cache TTLs — verify against current provider docs rather than assuming behavior, since this area changes across model/API versions.
