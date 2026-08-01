---
name: dotnet-dependency-management
description: Manage and audit NuGet package dependencies for .NET projects, covering version conflicts, transitive dependency resolution, vulnerability scanning, lock files, and central package management. Use when the user has a NuGet restore/version conflict error, wants a dependency vulnerability audit, or is setting up centralized package version management across multiple projects.
---

# .NET / NuGet Dependency Management

Use this skill for NuGet package dependency problems and hygiene, separate from build-failure diagnosis (dotnet-build-diagnostics) and general upgrade work (dotnet-upgrade-migration).

## When to Use
- NuGet restore fails with a version conflict or "unable to resolve" error
- User wants a vulnerability/audit scan of current package dependencies
- Setting up or troubleshooting Central Package Management (`Directory.Packages.props`)
- Transitive dependency pulled in an unexpected/conflicting version and needs pinning or resolution
- Deciding whether to use `packages.lock.json` for reproducible restores

## When Not to Use
- The restore succeeds but the build itself fails for other reasons, use dotnet-build-diagnostics instead
- Upgrading target framework version (net8 → net9) or language features, use dotnet-upgrade-migration instead — package version bumps that are part of a framework upgrade belong there

## Steps

1. **Reproduce the conflict.** `dotnet restore` with `-v:detailed` shows the dependency graph resolution; `dotnet list package --include-transitive` shows resolved versions including transitive ones, useful for spotting which top-level package pulled in a conflicting transitive version.

2. **Vulnerability audit.** `dotnet list package --vulnerable --include-transitive` surfaces known CVEs in restored packages with severity. Treat any `Critical`/`High` hit on a package actually reachable at runtime (not just a build-time-only tool) as a priority fix — upgrade to the patched version, or if no patch exists yet, evaluate whether the vulnerable code path is reachable in this app.

3. **Version conflict resolution**, in order of preference:
   - Let NuGet's normal nearest-wins resolution handle it if the conflict is benign (a transitive package bump is compatible).
   - Add an explicit `PackageReference` (or `Directory.Packages.props` entry under Central Package Management) pinning the version the app actually needs, so the intent is explicit rather than implicit from resolution order.
   - For genuinely incompatible major-version requirements from two dependencies, check if either has a newer release that aligns, or isolate the conflicting dependency (rare, usually only needed for native/interop packages).

4. **Central Package Management**, if not already in use and the repo has multiple projects: introduce `Directory.Packages.props` with `<ManagePackageVersionsCentrally>true</ManagePackageVersionsCentrally>` and move versions out of individual `.csproj` `PackageReference` entries — this is the standard way to keep package versions consistent across a multi-project solution and avoid drift.

5. **Lock files.** For services where reproducible restores matter (CI determinism, security review of exactly what ships), enable `<RestorePackagesWithLockFile>true</RestorePackagesWithLockFile>` and commit `packages.lock.json`. Note this makes restores stricter — a version bump must update the lock file or restore fails, which is the intended safety net, not a bug to work around.

6. **Propose the fix** as the exact `PackageReference`/`Directory.Packages.props` diff, including the target version and why (patches a CVE, resolves a conflict, aligns a transitive dependency).

## Reference Material
- Microsoft official docs: [dotnet list package](https://learn.microsoft.com/en-us/dotnet/core/tools/dotnet-list-package), [Central Package Management](https://learn.microsoft.com/en-us/nuget/consume-packages/central-package-management), [Lock files](https://learn.microsoft.com/en-us/nuget/consume-packages/package-references-in-project-files#locking-dependencies).
- `dotnet list package --vulnerable --include-transitive` and `dotnet list package --outdated` for audit and staleness checks.
- `dotnet/skills` (`dotnet-nuget` plugin) covers the same tool surface if deeper agent-driven tooling is needed.

## Notes
- A vulnerability finding on a package only used in test/build tooling (not shipped in the published artifact) is lower priority than one in a runtime dependency — state which category it is.
- Don't blanket-upgrade all packages to latest to "fix" one conflict — scope the version bump to what resolves the actual conflict or vulnerability, unrelated major-version bumps belong in a deliberate upgrade pass (dotnet-upgrade-migration).
- Prefer Central Package Management for any solution with more than a couple of projects — per-project version drift is a common source of "works on my machine" build differences.
