---
name: code-review-security-llm
description: Review LLM/AI integration code for the OWASP Top 10 for LLM Applications — prompt injection, sensitive information disclosure, improper output handling, excessive agency, system prompt leakage, and unbounded consumption. Use whenever the user asks for a security review of code that calls an LLM API (Anthropic, OpenAI, Bedrock, LangChain, etc.), builds an agent/tool-calling system, or asks if their AI integration is safe.
---

# Code Review, LLM/AI Security

Review prompt construction, tool definitions, output handling and agent autonomy.

## When to Use
- Code calls an LLM API (Anthropic SDK, OpenAI SDK, AWS Bedrock, LangChain, LlamaIndex, or direct HTTP to a model endpoint)
- Code defines tools/functions an LLM agent can call
- User asks if their AI/agent integration is safe, or wants a review before shipping an LLM-backed feature
- User asks about prompt injection, agent autonomy limits, or LLM output handling risk

## When Not to Use
- General API/database/input-validation security unrelated to LLM-specific risk, use code-review-security-data instead
- Auth/session/secrets review for the surrounding app (the LLM feature's login, not its prompt handling), use code-review-security-auth instead
- Full project security audit assembly, use code-review-security-report to compile this alongside the others
- The question is about API cost/spend rather than security risk (model choice, caching, token budgets), use llm-cost-optimizer instead — review both together on a real LLM feature
- Designing the runtime masking/redaction pipeline itself (not reviewing existing code for it), use llm-data-masking — come back here to review the implementation once it exists

## Steps

Trace three things first: what reaches the prompt, what the model can call, and where its output goes. Then check each risk in the OWASP list.

1. **LLM01 Prompt injection.** List every untrusted source that enters the context: chat input, retrieved documents, web pages, tickets, tool results. Each should arrive as data in a user or tool message, with none of it interpolated into system instructions. Assume some injection succeeds, and check what it could reach.

2. **LLM02 Sensitive information disclosure.** Look for credentials and personal data in prompts, stored conversations and traces. In RAG, retrieval must apply the requesting user's permissions, not the service account's.

3. **LLM05 Improper output handling.** Treat a completion like any user input. Follow it to each sink: browser, shell, SQL, interpreter, filesystem, outbound request. Require the normal defense for that sink (encoding, parameter binding, allowlist). Parse structured output against a schema and handle rejection.

4. **LLM06 Excessive agency.** For each tool, compare what it can do with what the feature needs. Narrow the arguments, run it with the end user's rights, and require approval for irreversible effects. Check that the approval is enforced in code rather than requested in the prompt.

5. **LLM07 System prompt leakage.** Assume users can read the system prompt. Report secrets or authorization rules that live only there, and places that return it (errors, logs, client bundles).

6. **LLM10 Unbounded consumption.** Look for missing caps on input size, output tokens, agent turns, retries, concurrency and spend per user.

7. **Not visible in code:** LLM03 supply chain, LLM04 data and model poisoning, LLM08 vector and embedding weaknesses, LLM09 misinformation. Say what evidence is needed and who holds it, for example the model registry, the vector store policy or the product owner.

## Reference Material
- [OWASP Top 10 for LLM Applications 2025](https://genai.owasp.org/resource/owasp-top-10-for-llm-applications-2025/)
- code-review-security-data for the rest of the codebase

## Notes
- Give fixes in terms of the SDK in use, naming the parameter or call to change.
- Rate a tool with unrestricted file, shell or database access as critical unless something outside the model limits it.
- Good behavior in testing is not a control.
