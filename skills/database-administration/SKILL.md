---
name: database-administration
description: Operate production databases — high availability architecture, disaster recovery/backup strategy, performance tuning, and capacity planning across relational and NoSQL engines. Use when setting up HA/replication, designing a backup/DR strategy, diagnosing database performance issues, or planning capacity for a production database. Engine-agnostic operations concern, not EF Core/application-layer query review (dotnet-data-access covers that).
---

# Database Administration

Use this skill for production database operations — availability, backup/recovery, and performance at the database-engine level — as opposed to application-layer query/ORM review (dotnet-data-access covers EF Core specifically).

## When to Use
- Setting up or reviewing high-availability/replication architecture for a database
- Designing or auditing a backup and disaster-recovery strategy
- Database performance is degraded and needs engine-level diagnosis (not just query-shape review)
- Capacity planning for a production database (storage growth, connection limits, IOPS)
- Choosing between engines or HA topologies for a new database

## When Not to Use
- The issue is EF Core query shape, N+1, or migration safety, use dotnet-data-access instead
- General input validation or SQL injection review, use code-review-security-data instead
- The database runs on Terraform-managed infrastructure and the question is about the IaC itself, use terraform-authoring/terraform-review for the resource definition, this skill for the operational database concerns

## Steps

1. **Define the actual availability requirement before choosing an HA topology.** RTO (how fast must it recover) and RPO (how much data loss is tolerable) drive the architecture choice — don't default to the most redundant/expensive option without these numbers. Options in increasing cost/complexity: single instance with backups (highest RTO/RPO, lowest cost), primary-replica with manual failover, primary-replica with automated failover, multi-region active-active (lowest RTO/RPO, highest cost and complexity).

2. **Replication design**: confirm replication lag is monitored, not just replication status — a "healthy" replica that's minutes behind is a silent RPO violation waiting to surface during a failover. For synchronous replication, confirm the latency cost to the primary is acceptable for the write path; for asynchronous, confirm the business accepts the potential data loss window.

3. **Backup strategy, verified not assumed**: automated backups on a schedule matching the RPO requirement, backups stored in a separate failure domain from the primary (different region/account at minimum), and — critically — **restore tested periodically**, not just backup-taken. An untested backup is a hypothesis, not a recovery plan. Confirm point-in-time recovery is available and understood if the engine supports it, since a single daily snapshot alone often doesn't meet a tight RPO.

4. **Performance diagnosis, engine-level**: check for missing/unused indexes, lock contention and blocking queries, connection pool exhaustion (too many connections vs the engine's max, or the pool sized wrong relative to app instance count), and slow-query logs for the actual worst offenders rather than guessing. Distinguish a query-shape problem (send back to dotnet-data-access or the app team) from an infrastructure problem (undersized instance, disk IOPS ceiling, insufficient memory for working set).

5. **Capacity planning**: project storage growth from actual trend data, not a one-time estimate — set alerting well before hitting a hard limit (disk full is a full outage for most engines, not a graceful degradation). Watch connection limits against actual peak concurrent connections, including from background jobs/migrations, not just steady-state app traffic.

6. **Security baseline** (cross-reference aws-iam-security-review for the IAM angle, this is the DB-engine-specific layer): encryption at rest and in transit enabled, least-privilege database users (separate accounts for app read/write, migrations, and admin/backup use — never one shared superuser), and audit logging enabled for privileged operations.

## Reference Material
- Engine-specific HA/replication documentation (RDS Multi-AZ, Aurora Global Database, MongoDB replica sets, etc. — verify current capability against the specific engine and version in use)
- Composes with dotnet-data-access (application-layer query review), aws-iam-security-review (database access control), aws-observability-monitoring (replication lag and performance alerting)

## Notes
- An untested backup restore is the single most common false sense of security in database operations — schedule and actually run restore drills, don't just confirm backup jobs complete.
- Replication lag monitoring is as important as replication status monitoring — "replica is connected" and "replica is caught up" are different claims.
- Get the RTO/RPO number from the business before designing HA/DR — architecture chosen without it tends to either overspend on unneeded redundancy or under-deliver on an unstated requirement.
