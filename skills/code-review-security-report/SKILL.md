---
name: code-review-security-report
description: Assemble a full project security audit into a single executive report, and review logging and monitoring practices. Covers project structure and entry point mapping, executive summary writing, severity tiered vulnerability lists, compliance checklists (OWASP Top 10, PCI DSS, GDPR, SOC 2), and logging and monitoring hygiene including sensitive data leakage in logs. Use this after running the other code review security skills, or whenever the user asks for a full security report, an executive summary, a compliance checklist, or a logging and monitoring review.
---

# Code Review, Security Reporting and Logging

Use this skill to kick off a full security audit with a project map, and to compile findings from other code review skills into one executive report. Also use it standalone for a logging and monitoring review.

## When to Use
- User asks for a full or comprehensive security report across the whole codebase
- User asks for an executive summary of security findings
- User asks for a compliance checklist, OWASP Top 10, PCI DSS, GDPR, or SOC 2
- User asks for a logging and monitoring review, or whether sensitive data is being logged

## When Not to Use
- User wants one specific finding on auth, data, resilience, or LLM/AI security, use the matching specific skill instead and bring the result here only when they want it consolidated

## Steps

### Initial Project Mapping (do this first on a fresh audit)
1. Identify all entry points (app.js, server.js, main.py, or equivalent).
2. Map all routes and endpoints.
3. Trace the middleware chain and its order.
4. List external service integrations.
5. List database connection points.
6. Trace the authentication and authorization flow.
7. Locate file upload handling.
8. Confirm whether API rate limiting exists.

Start by reading package.json or equivalent manifest for dependency risk, the main server file for middleware configuration, and all route and middleware files.

### Logging and Monitoring
9. **Sensitive data in logs.** Confirm passwords, tokens, PII, and card numbers are never logged.
10. **Security event logging.** Confirm failed logins, authorization failures, input validation failures, and system errors are logged.
11. **Log injection.** Confirm user input is sanitized before being written to logs, structured logging in use.
12. **Log storage and retention.** Confirm secure storage, rotation policy, backup strategy.
13. **Monitoring and alerting.** Confirm unusual activity detection, error rate monitoring, and performance anomaly alerts exist.

### Executive Report Assembly
Once findings exist (from this skill's mapping step or from code-review-security-auth and code-review-security-data), assemble:

- **Executive summary**: overall posture (Critical, High, Medium, Low), vulnerability count by severity, immediate actions required
- **Critical vulnerabilities**: fix immediately, with CVE references if applicable
- **High priority issues**: fix within 1 week, with code locations
- **Medium priority issues**: fix within 1 month
- **Low priority issues**: fix in next release
- **Recommendations**: implementation priorities, tools to adopt, process improvements, training needs
- **Compliance checklist**: OWASP Top 10 coverage, PCI DSS if payments are handled, GDPR if EU data is handled, SOC 2 if relevant
- **Secure code examples** for each vulnerability class found
- **Testing guide**: curl commands or test scripts to verify each fix landed

## Output Format

Use severity tiers consistently across the whole report. Every finding keeps its title, severity, CWE if applicable, exact evidence location, exploitability notes, and remediation. Close with a summary risk score 0 to 10 and the prioritized fix list.

## Scripts
- `scripts/risk_score_aggregator.py` (stdlib only) — takes a JSON array of finding-count records (severity, confidence, count) and computes the 0-10 risk score and fix-priority ordering deterministically, instead of eyeballing it. Example: `python scripts/risk_score_aggregator.py findings.json`

## Reference Material
- [OWASP Top 10](https://owasp.org/Top10/) — official vulnerability category reference the compliance checklist maps to.
- Official compliance sources when applicable: [PCI Security Standards Council](https://www.pcisecuritystandards.org/), [GDPR full text](https://gdpr-info.eu/), [AICPA SOC 2](https://www.aicpa-cima.com/resources/landing/system-and-organization-controls-soc-suite-of-services).

## Notes
- Be concrete. Cite exact code locations and identifiers.
- Do not invent files, functions, or dependency names that are not present.
- This is the assembly and mapping layer, run the auth, data, resilience, and (if the codebase integrates an LLM) llm skills first on a full audit, then bring the results here to build the executive report.
