---
name: github-actions-efficiency
description: Cut GitHub Actions minutes and wall-clock time without losing coverage — runner OS billing multipliers, trigger hygiene, concurrency cancellation, dependency caching, matrix discipline, and auditing scheduled crons. Use when CI is burning included minutes, runs feel slow, a new repo's workflows are being set up, or an existing workflow is being reviewed for waste.
---

# GitHub Actions Efficiency

Use this skill to reduce GitHub Actions cost and run time on a repo that already has CI, as opposed to authoring workflow YAML correctness (a syntax/validity concern) or scheduling orchestration bots — this is specifically the cost/performance discipline.

## When to Use
- GitHub Actions minutes are burning through the included quota on a private repo
- CI runs feel slow and the user wants to speed them up
- Setting up workflows for a new repo and want to avoid common waste from the start
- Reviewing an existing `.github/workflows/` for cost or time waste

## When Not to Use
- The workflow YAML itself is invalid or won't parse/load — that's a syntax correctness problem, not an efficiency one; fix the YAML first, then apply this skill
- Designing what a workflow should functionally do (build/test/deploy logic), as opposed to how efficiently it runs
- The repo is public — Actions minutes are free on public repos, so minute-cost optimization doesn't apply (wall-clock speed still can)
- Setting up a Terraform-specific CI/CD pipeline from scratch, use terraform-authoring instead — that skill covers initial plan-on-PR/apply-on-merge setup, this one optimizes a pipeline that already exists

## Steps

1. **Confirm billing exposure first.** Actions minutes bill against a monthly included quota on private repos; public repos run free. If the repo is public, skip straight to wall-clock speed concerns — cost optimization doesn't apply.

2. **Account for the runner OS billing multiplier** before optimizing anything else — it dominates cost more than almost any other single factor: Linux runners bill at 1x, Windows at 2x, macOS at 10x. A slow macOS job costs far more than an equally slow Linux job. Default to `ubuntu-latest` unless the job genuinely needs a specific OS (native builds, platform-specific testing) — don't run cross-platform matrix jobs "just in case" if only one platform is actually shipped or tested in practice.

3. **Fix trigger hygiene.** The most common silent double-cost: a workflow triggering on both `push` and `pull_request` for the same commit runs it twice. Scope triggers deliberately — `pull_request` for PR validation, `push` scoped to specific branches (e.g. `main`) for deploy-relevant workflows, not both firing on every commit in a PR branch.

4. **Add concurrency cancellation** so superseded runs don't keep billing after a newer commit supersedes them:
   ```yaml
   concurrency:
     group: ${{ github.workflow }}-${{ github.ref }}
     cancel-in-progress: true
   ```
   Without this, pushing 5 commits to a PR in quick succession can run and bill for all 5, even though only the last one's result matters.

5. **Cache dependencies keyed on the lockfile**, not on a static key or no cache at all. A cache key like `${{ runner.os }}-deps-${{ hashFiles('**/package-lock.json') }}` (or the language-appropriate lockfile) invalidates automatically only when dependencies actually change, giving cache hits on every run that doesn't touch dependencies. A missing or badly-keyed cache means every run re-downloads/re-installs from scratch.

6. **Apply matrix discipline.** Every additional matrix dimension multiplies job count and cost. Before adding a matrix axis (OS x version x config), confirm each combination is actually load-bearing — dropped support for a version or platform should mean removing it from the matrix, not leaving it running unused. `fail-fast: true` (the default) stops the rest of a matrix once one leg fails, saving the remaining legs' cost unless the workflow genuinely needs full-matrix results even on failure.

7. **Audit scheduled (`cron`) workflows separately** — they bill continuously regardless of whether anyone's actively working, unlike push/PR-triggered workflows. Check: does this cron job need to run this often? Does it need this runner OS? A daily macOS cron job left over from a one-time need is easy to miss and quietly expensive.

8. **Right-size job splitting.** Splitting one long job into several parallel jobs reduces wall-clock time but can increase total billed minutes (per-job overhead, redundant setup/checkout steps) — optimize for wall-clock only when that's the actual complaint; optimize for total minutes when cost is the complaint. They're not the same target.

## Reference Material
- GitHub Actions billing documentation — current per-minute rates and the OS multiplier table (verify current multipliers before quoting exact numbers, GitHub has changed these before)
- GitHub Actions concurrency and caching documentation for exact syntax

## Notes
- The OS multiplier is the highest-leverage single check — before tuning caching or matrix size, confirm nothing is running on macOS/Windows without a real reason.
- A cache that's keyed too broadly (e.g. a static key never invalidated) silently serves stale dependencies, which is worse than no cache — key correctness matters as much as key existence.
- `cancel-in-progress: true` is safe for CI/test workflows but reconsider it for deploy workflows where an in-progress deployment shouldn't be cancelled mid-flight by a newer push — scope concurrency groups accordingly.
