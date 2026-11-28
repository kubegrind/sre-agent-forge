---
name: github-actions-efficiency
description: Reduce GitHub Actions cost and run time — runner OS cost, trigger hygiene, concurrency cancellation, dependency caching, matrix discipline, and auditing scheduled crons. Use when CI is burning included minutes, runs feel slow, a new repo's workflows are being set up, or an existing workflow is being reviewed for waste.
---

# GitHub Actions Efficiency

Reduce the cost and run time of existing GitHub Actions workflows.

## When to Use
- GitHub Actions minutes are burning through the included quota on a private repo
- CI runs feel slow and the user wants to speed them up
- Setting up workflows for a new repo and want to avoid common waste from the start
- Reviewing an existing `.github/workflows/` for cost or time waste

## When Not to Use
- The workflow YAML itself is invalid or won't parse/load — that's a syntax correctness problem, not an efficiency one; fix the YAML first, then apply this skill
- Designing what a workflow should functionally do (build/test/deploy logic), as opposed to how efficiently it runs
- The repo is public — Actions minutes are free on public repos, so minute-cost optimization doesn't apply (wall-clock speed still can)
- Setting up a Terraform-specific CI/CD pipeline from scratch, use terraform-authoring instead — this skill optimizes a pipeline that already exists

## Steps

1. **Confirm billing exposure.** Private repos bill against a monthly quota. Public repos run free on standard runners, so only wall-clock time matters.

2. **Check the runner OS first.** Linux is cheapest, Windows costs more, and macOS costs roughly ten times as much per minute. Check [current rates](https://docs.github.com/en/billing/reference/actions-runner-pricing) before quoting numbers. Use `ubuntu-latest` unless the job needs another OS.

3. **Fix triggers.** `push` and `pull_request` on the same commit run the workflow twice. Use `pull_request` for validation and `push` limited to branches such as `main`.

4. **Cancel superseded runs:**
   ```yaml
   concurrency:
     group: ${{ github.workflow }}-${{ github.ref }}
     cancel-in-progress: true
   ```

5. **Cache on the lockfile**, for example `${{ runner.os }}-deps-${{ hashFiles('**/package-lock.json') }}`.

6. **Limit the matrix.** Each axis multiplies jobs. Remove versions and platforms you no longer support. Keep `fail-fast: true` unless every leg's result is needed.

7. **Audit `cron` workflows.** They bill whether or not anyone is working. Check the frequency and the OS.

8. **Split jobs for the right goal.** Splitting cuts wall-clock time but adds setup minutes. Decide which one is the complaint.

## Reference Material
- GitHub Actions concurrency and caching documentation for exact syntax

## Notes
- A cache that's keyed too broadly (e.g. a static key never invalidated) silently serves stale dependencies, which is worse than no cache — key correctness matters as much as key existence.
- `cancel-in-progress: true` is safe for CI/test workflows but reconsider it for deploy workflows where an in-progress deployment shouldn't be cancelled mid-flight by a newer push — scope concurrency groups accordingly.
