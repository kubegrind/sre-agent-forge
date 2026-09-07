---
name: code-review-security-auth
description: Review authentication, authorization, session, cookie, and secrets management security in a software project. Covers password hashing, JWT handling, refresh token rotation, brute force protection, RBAC, BOLA and IDOR, multi-tenant isolation, session and cookie flags, CSRF, and hardcoded secrets. Use this whenever the user asks for a security review of login, auth, sessions, tokens, permissions, or secrets, or wants an authentication or authorization audit.
---

# Code Review, Authentication and Authorization Security

Use this skill to run a focused security review of identity, access control, and secrets handling. This is the highest severity category of code review, treat findings as security incidents in waiting, not style issues.

## When to Use
- User asks for an authentication, authorization, or auth flow security review
- User asks about JWT handling, session security, or password storage
- User asks whether an endpoint has proper permission checks, ownership checks, or role checks
- User asks for a secrets audit or wants to know if credentials are hardcoded

## When Not to Use
- User wants a general code quality review, use code-review-quality instead
- User wants review of input validation unrelated to auth, use code-review-security-data instead
- Designing a runtime pipeline to mask sensitive identifiers before sending live data to an external LLM (not scrubbing static secrets from code/config), use llm-data-masking instead

## Steps

### Authentication
1. **Password hashing.** Confirm bcrypt or equivalent with salt rounds 10 or higher, async not sync, no double hashing on update.
2. **Token strength and storage.** JWT secrets and keys not hardcoded, loaded from env or secret manager, separate keys for access vs refresh, strong entropy or asymmetric signing with a rotation plan.
3. **Token settings.** Access token TTL 5 to 15 minutes, refresh token TTL 7 to 30 days, algorithms/issuer/audience/subject/exp all enforced in verify, never in decode alone.
4. **Refresh token handling.** Rotation on every use, reuse detection that revokes the full session family, stored in HttpOnly Secure SameSite cookie not localStorage.
5. **Session invalidation.** Password change or reset invalidates previously issued tokens.
6. **Brute force protection.** Rate limiting and progressive backoff on login, reset, and verify endpoints.
7. **Account enumeration.** Generic errors and consistent timing for user not found vs bad password.
8. **Password reset flow.** Tokens generated with strong randomness, hashed at rest, short TTL, one time use.
9. **Email verification.** One time short TTL tokens, verified server side, not settable via mass assignment.

### Authorization
10. **BOLA / IDOR.** Ownership or tenant checks on every object level route, identifiers in URL, body, or query cannot be manipulated to access other users data.
11. **Function level authorization.** Every privileged route has a server side role or permission check, not just a UI level restriction.
12. **RBAC implementation.** Roles map explicitly to permissions, deny by default, roles cannot be set or changed by the client.
13. **Privilege escalation.** Update endpoints do not allow client controlled role, tenantId, or isAdmin fields.
14. **Multi-tenant isolation.** Tenant constraints injected server side, never trusted from client input.
15. **Field level authorization.** Sensitive fields excluded from responses for non privileged users.
16. **Middleware ordering.** Auth middleware always runs before the handler, including on nested routers.
17. **Debug and seed routes.** No unprotected debug, seed, or reset endpoints reachable in production.

### Session and Cookies
18. **Session configuration.** Secure flag, HttpOnly flag, SameSite attribute, session timeout, session regeneration after login.
19. **Cookie security.** Appropriate flags on all cookies, no sensitive data stored in cookies, proper domain and path scoping.
20. **CSRF protection.** Token based or SameSite based protection on state changing endpoints and the refresh route.
21. **Session storage.** Not using default in memory session store in production, backed by Redis or database with cleanup.

### Secrets Management
22. **Hardcoded secrets scan.** API keys, database passwords, JWT secrets, encryption keys, flag any hit as critical.
23. **Environment variable usage.** All secrets in env vars, .env excluded from git, separate configs per environment.
24. **Rotation capability.** Database passwords, API keys, and certificates can be rotated without code changes.

## Output Format

For each finding, provide:
- Title, severity (Critical, High, Medium, Low), CWE reference if applicable
- Evidence: exact file, function, or line reference, never invented
- Exploitability notes and, where safe, a minimal reproduction outline, no real secrets
- Remediation: precise code-level fix or config change plus defense in depth guidance
- A checklist diff, which items from the steps above are pass, fail, or not applicable

Close with a summary risk score 0 to 10 and the top 3 to 5 fixes that reduce risk fastest.

## Reference Material
- OWASP Cheat Sheet Series (official): [Authentication](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html), [Session Management](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html), [Password Storage](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html), [Authorization](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html).
- [OWASP Top 10](https://owasp.org/Top10/) — A01 Broken Access Control, A07 Identification and Authentication Failures.

## Notes
- Be concrete. Cite exact code locations and identifiers.
- Do not invent files or functions that are not present in the code shown.
- Any hardcoded secret or missing ownership check on a data endpoint is critical by default, do not downgrade it without strong justification.
