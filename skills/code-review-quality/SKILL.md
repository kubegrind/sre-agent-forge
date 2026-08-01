---
name: code-review-quality
description: Review code quality, architecture, and maintainability of a software project. Covers architecture and separation of concerns, SOLID principles, design pattern usage, naming and readability, complexity and duplication metrics, and test coverage. Use this whenever the user asks for a code review, code quality audit, architecture review, refactor recommendations, or wants to know if their codebase follows good engineering practice, even if they do not use the words code quality explicitly.
---

# Code Review, Quality and Architecture

Use this skill to run a structured quality review of a codebase. It combines architecture review, SOLID principles, design pattern usage, naming and readability, complexity and duplication metrics, and test coverage into one workflow.

## When to Use
- User asks for a code review, code quality audit, or refactor recommendations
- User asks whether their codebase follows good architecture or SOLID principles
- User wants to know where technical debt or complexity is concentrated
- User is preparing a codebase for handover, audit, or a new team member

## When Not to Use
- User wants a security specific review, use code-review-security-auth or code-review-security-data instead
- User wants a one line answer about a single function, just answer directly

## Steps

1. **Architecture pass.** Identify the architectural pattern in use (MVC, layered, microservices, or other). Map layer dependencies and data flow. Flag circular dependencies, God objects or modules doing too much, and missing abstractions. Rate modularity 1 to 10 with justification.

2. **SOLID principles pass.** Check each principle against real code:
   - Single Responsibility: does each module have one reason to change
   - Open/Closed: hardcoded switch or if/else chains that should be polymorphic
   - Liskov Substitution: derived classes that break expected base behavior
   - Interface Segregation: interfaces too large, clients depending on unused methods
   - Dependency Inversion: dependence on concretions instead of abstractions, missing dependency injection

3. **Design pattern pass.** Look for creational (singleton, factory, builder), structural (adapter, facade, decorator, proxy), behavioral (strategy, observer, chain of responsibility, command), and domain patterns (repository, service layer, DTO). For each pattern found, judge whether it fits the use case, is implemented correctly, and whether a simpler solution would work.

4. **Naming and readability pass.** Check naming conventions (descriptive vs cryptic, camelCase vs snake_case consistency), self documenting code vs excessive comments, magic numbers and strings, complex boolean expressions, and function signatures with too many parameters (more than 3 is a smell) or boolean parameters.

5. **Complexity and duplication pass.** Flag functions with cyclomatic complexity above 10, deep nesting, functions over 50 lines, files over 300 lines, and classes over 500 lines. Separately scan for exact duplicates, near duplicates with renamed variables, structural duplicates, and duplicated constants or config. Estimate duplication percentage and suggest an extraction method.

6. **Test coverage pass.** Assess unit, integration, and end to end coverage. Check test naming clarity, arrange act assert pattern, test independence, and mock usage. Flag brittle tests, missing error scenario tests, and missing edge case tests.

## Output Format

For each finding, provide:
- Title and a 1 to 10 importance score
- Exact file, function, or line reference, never invented
- A precise remediation, code snippet preferred over prose
- If context is missing to confirm a finding, mark it Unable to verify and state what evidence would confirm it

Close with a short prioritized list of the top fixes that improve maintainability fastest. If the user has an audits folder convention, write the report there as a markdown file, otherwise present it inline.

## Reference Material
- [ISO/IEC 25010](https://iso25000.com/index.php/en/iso-25000-standards/iso-25010) — the official software quality characteristics model (maintainability, reliability, performance efficiency) this review's rating criteria draw from.
- Language-specific complexity linters (radon for Python, ESLint complexity rule for JS/TS, gocyclo for Go) — prefer their exact cyclomatic complexity numbers over an eyeballed estimate when available.

## Notes
- Be concrete. Cite exact code locations and identifiers, never generic advice.
- Do not invent files, functions, or metrics that are not present in the code shown.
- Prefer minimal, drop in fix snippets over long explanations.
