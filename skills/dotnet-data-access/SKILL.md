---
name: dotnet-data-access
description: Review and troubleshoot .NET data access code, primarily Entity Framework Core, covering DbContext lifetime/design, migrations, LINQ-to-SQL translation issues, N+1 query problems, and query performance. Use when the user pastes EF Core code for review, has a migration failing or drifting from the model, or asks why a query is slow or generating unexpected SQL.
---

# .NET Data Access & Entity Framework Core

Use this skill for EF Core (and general ADO.NET/Dapper) data access review and troubleshooting, separate from runtime performance investigation at the process level (dotnet-diagnostics).

## When to Use
- Reviewing EF Core `DbContext`/entity/query code before merge
- A query is slow or generates unexpected/inefficient SQL
- N+1 query pattern suspected (many small queries instead of one joined query)
- EF Core migration is failing, out of sync with the model, or needs a review before applying to production
- `DbContext` lifetime/scoping bug (works in one request path, breaks in another — usually a DI scope mismatch)

## When Not to Use
- The database itself is the bottleneck (missing index, lock contention at the DB engine level), HA/DR/replication, or capacity planning, use database-administration instead — this skill covers the .NET/EF Core side of the query, that one covers the database engine itself
- General input validation or SQL injection review unrelated to EF Core's own query generation, use code-review-security-data instead
- Process-level memory/CPU investigation once a data-access issue is confirmed as the trigger, use dotnet-diagnostics for the runtime-level trace

## Steps

1. **DbContext lifetime check.** Confirm `DbContext` is registered scoped (default and correct for almost all web/API workloads) not singleton — a singleton `DbContext` shared across requests causes threading bugs and stale-tracked-entity issues. For background services or Lambda (which may not have a per-request DI scope), confirm a new scope/`DbContext` is created per unit of work, not reused across invocations.

2. **N+1 detection.** Look for a query in a loop (`foreach` over a collection, then a per-item `.Where(...).First()` or lazy-loaded navigation property access) — this is the most common EF Core performance bug. Fix with eager loading (`.Include()`/`.ThenInclude()`), projection (`.Select()` into a DTO before materializing), or explicit batching.

3. **LINQ-to-SQL translation.** Check for client-side evaluation warnings (EF Core logs these) — a `.Where()` clause using a method EF can't translate to SQL silently pulls the full table into memory first. Confirm predicates use translatable expressions; move genuinely client-side logic to run after `.ToList()`/`.AsEnumerable()` deliberately, not by accident.

4. **Projection over full entity loads.** For read-only queries (list views, reports), confirm `.Select()` into a DTO/projection is used instead of materializing full tracked entities — this avoids unnecessary change tracking and column fetches. Use `.AsNoTracking()` for read-only queries that do materialize entities.

5. **Migration review.** Diff the generated migration against the intended model change — confirm no unintended column drops/renames (EF Core sometimes interprets a rename as drop+add, losing data unless corrected with an explicit `RenameColumn`). Confirm the migration is reversible or that irreversibility is intentional and documented. Never apply a migration with a column/table drop to production without confirming the data loss is intended.

6. **Query performance.** For a slow query, get the actual generated SQL (`ToQueryString()` or EF Core logging) and check for missing `Include` causing extra roundtrips, missing filters pushed to the database vs applied in memory, and whether an index exists for the filtered/joined columns (index creation itself is a DB-engine concern, but EF Core's query shape determines what index would help).

## Reference Material
- Microsoft official docs: [EF Core performance diagnosis](https://learn.microsoft.com/en-us/ef/core/performance/), [Advanced performance topics (N+1, tracking)](https://learn.microsoft.com/en-us/ef/core/performance/advanced-performance-topics), [Application vs. database evaluation](https://learn.microsoft.com/en-us/ef/core/querying/client-eval).
- `DbContext.Database.GenerateCreateScript()` / query logging / `ToQueryString()` for inspecting actual generated SQL.
- `dotnet/skills` (`dotnet-data` plugin) covers the same tool surface if deeper agent-driven tooling is needed.

## Notes
- Cite the exact LINQ query and, where possible, the generated SQL — "this query is slow" without the SQL is not an actionable finding.
- A migration that drops or renames a column is a production data-loss risk by default — flag it as the highest priority item in any migration review.
- Don't recommend switching away from EF Core (e.g. to raw ADO.NET/Dapper) as a first response to a performance problem — most EF Core performance issues are query-shape or tracking-configuration problems, fixable without abandoning the ORM.
