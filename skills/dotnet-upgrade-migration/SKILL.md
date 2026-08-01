---
name: dotnet-upgrade-migration
description: Plan and execute .NET target framework upgrades (e.g. .NET 6/7/8 to a newer LTS/STS release) and related language-version/compatibility migrations. Covers breaking-change assessment, TFM (target framework moniker) updates, obsolete API replacement, and multi-project/solution-wide upgrade sequencing. Use when the user wants to upgrade a project's .NET version, asks what breaks in a framework upgrade, or is planning an EOL migration off an unsupported runtime.
---

# .NET Framework/Version Upgrade & Migration

Use this skill for planning and executing a .NET target framework upgrade, as distinct from routine package version bumps (dotnet-dependency-management).

## When to Use
- Upgrading a project/solution from one .NET version to another (e.g. net6.0 → net8.0)
- Runtime is approaching or past end-of-support and needs a migration plan
- User asks what will break before bumping the TargetFramework
- Multi-project solution upgrade needs sequencing (shared libraries before the apps that consume them)

## When Not to Use
- A single package's version needs bumping without a framework-version change, use dotnet-dependency-management instead
- The upgrade is already done and something broke at runtime, use dotnet-diagnostics (runtime behavior) or dotnet-build-diagnostics (build errors) depending on where it broke

## Steps

1. **Check current EOL status and target.** Confirm the current TFM's support status (Microsoft .NET support policy — STS releases get ~18 months, LTS ~3 years) and pick the target version: the current LTS unless there's a specific reason to track STS.

2. **Inventory breaking changes before touching code.** Read the official breaking-changes list for each version being crossed (upgrading net6→net8 crosses both the net7 and net8 breaking-change sets, not just net8's). Categorize by whether the app's code paths are actually affected — most breaking changes don't apply to any given app.

3. **Update the TFM and SDK pin.** Bump `<TargetFramework>` in each `.csproj` and `global.json`'s SDK version. For a multi-project solution, upgrade leaf dependencies (shared libraries with no internal project references) first, then work up the dependency graph — upgrading a consumer before its library dependency supports the new TFM causes avoidable build breaks.

4. **Resolve obsolete/removed API usage.** The compiler will flag most removed APIs as build errors; obsolete-but-not-yet-removed APIs show as warnings — treat `[Obsolete]` warnings on the upgrade path as must-fix now rather than deferred, since they're usually removed in the next version or two.

5. **Re-run the vulnerability and outdated-package check** (dotnet-dependency-management) after the TFM bump — some packages only ship framework-appropriate builds for the new TFM, and the upgrade is a natural point to also clear known CVEs.

6. **Test before and after on the new TFM**, not just "it builds." Multi-targeting temporarily (`<TargetFrameworks>net8.0;net9.0</TargetFrameworks>`) during the transition lets CI validate both versions until the old one is fully retired.

7. **Sequence the rollout**: non-production environments first, then production with a fast rollback path (the previous TFM's build artifact) available until the new version has run through a full traffic cycle.

## Reference Material
- Microsoft official docs: [.NET breaking changes](https://learn.microsoft.com/en-us/dotnet/core/compatibility/breaking-changes), versioned per release — always check the specific version range being crossed, not just the destination version. [.NET support policy](https://dotnet.microsoft.com/en-us/platform/support/policy) for LTS/STS timelines.
- `dotnet/skills` (`dotnet-upgrade` plugin) covers the same tool surface if deeper agent-driven migration tooling is needed.

## Notes
- Upgrading is not just a TFM string change — obsolete API removal and behavioral breaking changes (e.g. JSON serialization defaults, GC defaults, TLS defaults) are the parts that actually cause incidents if skipped.
- For a Lambda-hosted .NET function (e.g. `dotnet8` managed runtime), confirm the target AWS Lambda .NET runtime actually supports the new version before upgrading the project — AWS's supported runtime list lags a released .NET version by some months.
- Don't upgrade multiple major versions and change unrelated dependencies in the same change — keep the TFM bump isolated so a regression is easy to bisect.
