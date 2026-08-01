---
name: dotnet-diagnostics
description: Investigate .NET runtime performance problems and production incidents using the dotnet-trace/dotnet-dump/dotnet-counters/dotnet-gcdump toolchain. Covers high CPU, memory growth/leaks, thread pool starvation, deadlocks, and GC pressure in ASP.NET Core or Lambda-hosted .NET services. Use when a .NET service is slow, hanging, OOMing, or a user pastes a crash dump/trace and asks what's wrong.
---

# .NET Runtime Diagnostics & Performance Investigation

Use this skill to root-cause .NET runtime-level production problems (CPU, memory, threading, GC), as opposed to application logic bugs.

## When to Use
- .NET service (ASP.NET Core, worker service, Lambda) is slow, hung, or using excessive CPU/memory
- Suspected memory leak — working set grows over time and doesn't come back down
- Deadlock or thread pool starvation (requests queueing, `async void`/`.Result`/`.Wait()` blocking suspected)
- User has a crash dump, `dotnet-trace` nettrace file, or `dotnet-gcdump` output and wants it interpreted
- Investigating the runtime-level cause behind an incident already triaged in incident-response or aws-incident-response

## When Not to Use
- The bug is application logic, not runtime behavior (wrong output, wrong branch taken), review the code directly instead
- Build failures or slow builds, use dotnet-build-diagnostics instead
- The service is a container on AWS and the failure is scheduling/networking rather than in-process runtime behavior, use aws-eks-ecs-ops instead

## Steps

1. **Classify the symptom first**: CPU-bound (high CPU, requests slow but completing), memory (working set climbing, eventual OOM), or hang (requests never complete, thread count climbing). Each points to a different tool.

2. **CPU-bound**: capture a `dotnet-trace collect` CPU profile during the high-CPU window (`dotnet-trace collect -p <pid> --providers Microsoft-DotNETCore-SampleProfiler`), analyze the resulting nettrace for hot call stacks — look for unexpected allocations, synchronous I/O on hot paths, or LINQ/regex in tight loops.

3. **Memory growth**: take two `dotnet-gcdump collect -p <pid>` snapshots minutes apart, diff object counts by type — a steadily growing type (event handler references, cached collections, `HttpClient` instances not reused) is the leak candidate. Cross-check with `dotnet-counters monitor -p <pid>` for `gen-0/1/2 gc count`, heap size, and allocation rate trending up without corresponding collection.

4. **Hang/deadlock**: capture a full dump (`dotnet-dump collect -p <pid>`), load it (`dotnet-dump analyze`), and run `clrstack` on suspicious threads or `pstacks`/`threadpool` to spot threads blocked on `.Result`/`.Wait()`/lock contention. Thread pool starvation shows as many queued work items with few active threads and a slowly growing thread pool count.

5. **GC pressure specifically**: `dotnet-counters` `% time in GC` above ~10-15% sustained is a signal — check for large object heap (LOH) fragmentation from big array/string allocations, or Server GC vs Workstation GC misconfiguration for the workload's core count.

6. **State the finding as a causal chain**: allocation/blocking site → resource exhaustion → user-facing symptom, with the specific type/call stack as evidence, not a generic "memory leak" or "GC pressure" claim.

## Reference Material
- Microsoft official docs: [.NET diagnostic tools overview](https://learn.microsoft.com/en-us/dotnet/core/diagnostics/tools-overview), [Debug a memory leak](https://learn.microsoft.com/en-us/dotnet/core/diagnostics/debug-memory-leak), [dotnet-trace](https://learn.microsoft.com/en-us/dotnet/core/diagnostics/dotnet-trace).
- `dotnet-trace`, `dotnet-dump`, `dotnet-counters`, `dotnet-gcdump` — install via `dotnet tool install -g <name>` if not present.
- `dotnet/skills` (`dotnet-diag` plugin) covers the same tool surface if deeper agent-driven diagnostics are needed.

## Notes
- Always capture the dump/trace during the bad window, not after recovery — post-incident captures miss the causal state.
- Don't guess GC settings changes (Server GC, concurrent GC, heap hard limit) without counters data showing which knob is actually the bottleneck — wrong GC config is a common cargo-culted "fix" that doesn't address the real cause.
- Collecting a full dump on a production pod/container is safe but pauses the process briefly — confirm with the user before doing it against a live user-facing instance if there's a healthy replica to fail over to first.
