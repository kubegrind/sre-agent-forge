---
name: code-review-resilience
description: Review error handling, exception flow, and fault tolerance in a software project. Covers centralized error handling, error category consistency, async error handling, retries, circuit breakers, bulkheads, graceful degradation, and timeout configuration. Use this whenever the user asks about error handling, resilience, fault tolerance, reliability, or what happens when a dependency fails or times out.
---

# Code Review, Resilience and Error Handling

Use this skill to review how a system handles failure, from a single unhandled exception up to full dependency outages.

## When to Use
- User asks for a review of error handling or exception handling
- User asks about resilience, fault tolerance, timeouts, retries, or circuit breakers
- User is debugging an incident caused by a dependency failure or cascading error
- User wants to know what happens if the database, an API, or the file system fails

## When Not to Use
- User wants a general code quality review, use code-review-quality instead
- User wants a security review of input handling, use code-review-security-data instead
- User wants to design and run an actual fault-injection experiment rather than review existing resilience patterns in code, use chaos-engineering instead

## Steps

1. **Error handling consistency.** Check for a centralized error handler, uniform handling across the codebase, and whether custom error classes are used instead of generic errors.

2. **Error category check.** Verify errors are categorized correctly: validation (400), authentication (401), authorization (403), not found (404), rate limit (429), server (500). Confirm status codes match the actual failure.

3. **Async error handling.** Look for unhandled promise rejections, missing async middleware wrappers, uncaught callback errors, and unhandled event emitter errors.

4. **Error recovery mechanisms.** Check for graceful degradation, retry logic with exponential backoff and a maximum retry limit, circuit breakers with failure detection and recovery testing, and bulkhead pattern for resource isolation (thread pools, connection pools).

5. **Error information exposure.** Confirm stack traces and internal details are not exposed in production, error logging is complete enough to debug, and user facing messages are friendly without leaking internals.

6. **Exception flow trace.** Pick the critical failure paths, database connection failure, third party API timeout, invalid input, authentication failure, file system error, and trace each one: where is it caught, how is it transformed, what gets logged, what does the user see, is system state left consistent.

7. **Anti-pattern check.** Flag swallowed exceptions (empty catch blocks), generic catch-all handlers hiding specific errors, errors used for flow control, missing error boundaries, and inconsistent error response formats.

8. **Resilience rating.** Check timeout configuration on HTTP requests, database queries, and long running operations. Check retry idempotency. Rate overall resilience 1 to 10 with specific gaps.

## Output Format

For each finding, provide:
- Title and a 1 to 10 importance score
- Exact file, function, or line reference, never invented
- A precise remediation, code snippet preferred over prose
- If context is missing, mark Unable to verify and state what evidence would confirm it

Close with a standardized error handling template the team can adopt, and a short prioritized list of the fixes that reduce production risk fastest.

## Reference Material
- [Azure Architecture Center — Cloud Design Patterns](https://learn.microsoft.com/en-us/azure/architecture/patterns/) (Retry, Circuit Breaker, Bulkhead) — official pattern definitions this review's error-recovery checks are based on.
- [Google SRE Book — Addressing Cascading Failures](https://sre.google/sre-book/addressing-cascading-failures/) — official Google publication on cascading failure prevention.

## Notes
- Be concrete. Cite exact code locations and identifiers.
- Do not invent files or functions that are not present in the code shown.
- Prefer minimal, drop in fix snippets over long explanations.
