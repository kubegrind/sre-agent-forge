---
name: code-review-security-data
description: Review input validation, database security, API and infrastructure security, file upload handling, and business logic vulnerabilities in a software project. Covers SQL and NoSQL injection, command injection, XSS, path traversal, connection string security, least privilege database access, CORS, rate limiting, security headers, file upload validation, and race conditions in business logic. Use this whenever the user asks for a security review of inputs, an API, a database layer, file uploads, or business logic such as payments or transfers.
---

# Code Review, Data and Input Security

Use this skill to review everywhere untrusted input enters a system and everywhere data is stored or processed, plus the business logic built on top of it.

## When to Use
- User asks for a security review of input validation, an API, or a database layer
- User asks about injection vulnerabilities, XSS, path traversal, or file upload security
- User asks about business logic flaws like race conditions or price manipulation
- User asks for infrastructure level API security, CORS, rate limiting, or security headers

## When Not to Use
- User wants an auth, session, or secrets review, use code-review-security-auth instead
- User wants a general architecture or quality review, use code-review-quality instead
- Code calls an LLM API or defines agent tools and the review is about prompt injection, output handling, or agent autonomy, use code-review-security-llm instead

## Steps

### Input Validation
1. **Injection.** Check for SQL injection via raw queries or string concatenation, NoSQL injection via unvalidated operators like `$where` or `$ne`, and command injection via child process or system calls.
2. **XSS.** Check input sanitization, output encoding, and Content-Type headers.
3. **XXE.** Check XML parser configuration and file upload handling for external entity risk.
4. **Path traversal.** Check file system operations for unsanitized path input.
5. **Request validation.** Check body size limits, parameter pollution handling, type checking, and required field validation.

### Database Security
6. **Query safety.** Confirm parameterized queries or ORM bindings everywhere, flag direct string concatenation in queries as critical.
7. **Connection security.** No hardcoded credentials, connection uses TLS with certificate validation.
8. **Least privilege.** Application database user has only the permissions it needs, separate accounts for read only, migration, and admin use.
9. **Sensitive data.** Encryption at rest for critical fields, PII handled per GDPR or CCPA, retention and deletion policy enforced.
10. **Multi-tenant row isolation.** Server side ownership or tenant filters, not client supplied.
11. **Query limits.** Timeouts, connection pool limits, pagination caps to prevent unbounded scans.
12. **Raw query escape hatches.** Any `queryRaw`, `sequelize.query`, or `knex.raw` usage still uses parameterized bindings.

### API and Infrastructure
13. **CORS.** No wildcard origin in production, proper origin validation, correct credentials handling.
14. **Rate limiting.** Present on all endpoints, tighter limits on sensitive operations.
15. **Request size limits.** Body parser limits, file upload restrictions, JSON depth limits.
16. **Security headers.** CSP, X-Frame-Options, X-Content-Type-Options, Strict-Transport-Security present and correctly configured.
17. **Error handling.** No stack traces or internal details exposed in production responses.

### File Handling
18. **Upload validation.** Whitelist file types, not blacklist. Enforce size limits, sanitize filenames, verify MIME type and magic number, store outside the webroot, prevent direct execution.
19. **Malicious file protection.** Anti-virus scanning integration where relevant, zip bomb protection for archive uploads.

### Business Logic
20. **Race conditions.** Concurrent request handling, double spend prevention, inventory or balance consistency under load.
21. **Price and value manipulation.** Server side validation of price, discount, and currency, never trust client supplied values for anything financial.
22. **Workflow bypass.** Validation and approval steps cannot be skipped by calling endpoints out of order.
23. **Time based issues.** TOCTOU gaps, expiration bypass, timezone manipulation.
24. **Numeric edge cases.** Integer overflow, underflow, and negative value handling in calculations.

## Output Format

For each finding, provide:
- Title, severity (Critical, High, Medium, Low), CWE reference if applicable
- Evidence: exact file, function, or line reference, never invented
- Exploitability notes and, where safe, a minimal reproduction outline, no real secrets
- Remediation: precise code-level fix or config change plus defense in depth guidance
- A checklist diff, which items above are pass, fail, or not applicable

Close with a summary risk score 0 to 10 and the top 3 to 5 fixes that reduce risk fastest.

## Reference Material
- OWASP Cheat Sheet Series (official): [Injection Prevention](https://cheatsheetseries.owasp.org/cheatsheets/Injection_Prevention_Cheat_Sheet.html), [SQL Injection Prevention](https://cheatsheetseries.owasp.org/cheatsheets/SQL_Injection_Prevention_Cheat_Sheet.html), [Cross Site Scripting Prevention](https://cheatsheetseries.owasp.org/cheatsheets/Cross_Site_Scripting_Prevention_Cheat_Sheet.html), [File Upload](https://cheatsheetseries.owasp.org/cheatsheets/File_Upload_Cheat_Sheet.html).
- [OWASP Top 10](https://owasp.org/Top10/) — A03 Injection, A05 Security Misconfiguration.

## Notes
- Be concrete. Cite exact code locations and identifiers.
- Do not invent files or functions that are not present in the code shown.
- String concatenated queries and client trusted financial values are critical by default.
