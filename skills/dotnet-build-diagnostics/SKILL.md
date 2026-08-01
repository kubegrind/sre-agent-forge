---
name: dotnet-build-diagnostics
description: Diagnose failing or slow MSBuild/dotnet builds using binlog analysis. Covers build errors (MSB/CS error codes), slow build times, restore failures, multi-targeting issues, and incremental build not working. Use when `dotnet build`/`dotnet publish` fails with an unclear error, a build got slower over time, or the user pastes MSBuild output and asks what's wrong.
---

# .NET / MSBuild Build Diagnostics

Use this skill to diagnose build failures and build performance problems, as opposed to runtime problems (use dotnet-diagnostics for those).

## When to Use
- `dotnet build`/`dotnet publish`/`dotnet restore` fails and the error message alone doesn't make the cause obvious
- Build time has regressed (CI build got slower, local build takes minutes for a small change)
- Incremental build isn't working — every build is a full rebuild
- Multi-targeting (`TargetFrameworks`) or SDK-version-related build errors
- MSBuild error codes (MSB####) or C# compiler errors (CS####) need translating into a root cause and fix

## When Not to Use
- The build succeeds but the app fails at runtime, use dotnet-diagnostics instead
- NuGet package resolution/version conflict specifically, use dotnet-dependency-management instead
- The build is fine locally but fails only in CI due to environment/pipeline config, check the pipeline definition first, then come back here for the underlying MSBuild error

## Steps

1. **Get the real error, not the summary.** Re-run with `dotnet build -v:diag` or generate a binary log: `dotnet build -bl` produces `msbuild.binlog`. The binlog is authoritative — it captures every task, target, and property evaluation, which the console summary truncates.

2. **For build failures**, work backward from the first actual error (MSB#### or CS####), not later cascading ones — a single missing reference or bad property often causes a wall of downstream errors. Common categories:
   - **Restore failures** — package source unreachable, version conflict, `packages.lock.json` mismatch (see dotnet-dependency-management for the resolution itself).
   - **SDK/target framework mismatch** — project targets a framework not installed, or `global.json` pins an SDK version not present.
   - **Multi-targeting conditional logic** — `Condition` attributes on items/properties evaluating differently than expected per-TFM; check with `-pp` (preprocess) to see the fully expanded project.
   - **Task failures** — a custom MSBuild task or source generator throwing; check the binlog's task inputs/outputs for that node.

3. **For slow builds**, open the binlog in the MSBuild Structured Log Viewer (or query it programmatically) and look at:
   - Total wall time vs CPU time — low CPU utilization with high wall time suggests I/O-bound or serialized targets that could parallelize.
   - Which targets/tasks take the longest — repeated `ResolveAssemblyReferences` or design-time builds are common culprits.
   - Whether `RestoreUseSkipNonexistentTargets`/incremental build markers are actually being hit — if every target reruns, check for a property changing between runs (timestamps, absolute paths) that defeats up-to-date checks.

4. **For broken incremental build**, confirm `Inputs`/`Outputs` are correctly declared on custom targets (MSBuild only skips a target if it can prove outputs are newer than inputs), and that nothing forces a clean-like reset (e.g. `obj`/`bin` wiped between runs in CI, breaking incrementality by design there).

5. **Propose the fix** as the specific `.csproj`/`Directory.Build.props`/`global.json` change, with the property or target name, not a generic "check your build config."

## Reference Material
- Microsoft official docs: [MSBuild](https://learn.microsoft.com/en-us/visualstudio/msbuild/msbuild), [Obtain build logs with MSBuild binary log](https://learn.microsoft.com/en-us/visualstudio/msbuild/obtaining-build-logs-with-msbuild).
- `dotnet build -bl` (binlog) and the MSBuild Structured Log Viewer for interactive analysis.
- `dotnet/skills` (`dotnet-msbuild` plugin) covers the same tool surface if deeper agent-driven binlog analysis is needed.

## Notes
- Always ask for or generate a binlog before speculating on a build failure — console output alone is frequently misleading about the real root cause.
- CI-only build failures are usually environment drift (SDK version, restore cache, clean checkout exposing a missing `Directory.Build.props`) — compare the CI environment to local before assuming a code issue.
- Don't recommend `dotnet clean` / deleting `obj`/`bin` as a first troubleshooting step — it masks incremental-build bugs rather than fixing them, use it only once the real cause is understood.
