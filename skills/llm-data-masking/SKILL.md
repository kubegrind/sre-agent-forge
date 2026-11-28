---
name: llm-data-masking
description: Design a reversible masking/redaction pipeline for sensitive infrastructure identifiers (pod names, hostnames, account/cluster IDs, IPs, ARNs, tenant IDs) before logs, metrics, or traces are sent to an external LLM API, then restore the real values in the final output. Use when building or operating an SRE/ops agent that forwards raw observability data to Anthropic, OpenAI, or any provider outside the trust boundary, or when a compliance-sensitive environment (PCI, HIPAA, SOC2, multi-tenant) requires it.
---

# LLM Data Masking

Use this skill to design the runtime masking pipeline itself — not to review code that already calls an LLM (that's code-review-security-llm), and not to scrub secrets out of source (that's code-review-security-data). This is for the operational path: raw production data leaves your boundary for external LLM reasoning, and needs to come back identifiable to the human without ever having exposed real identifiers to the model.

## When to Use
- Building or operating an agent (incident-response, log-triage, chatops) that pulls live logs/metrics/traces/configs and forwards them to an external LLM API for reasoning
- Compliance requirement (PCI, HIPAA, SOC2, GDPR, multi-tenant data isolation) forbids raw customer or infra identifiers leaving the environment
- User asks how to redact, mask, anonymize, or pseudonymize data before an LLM call, or asks "is it safe to send these logs to Claude/GPT"

## When Not to Use
- The LLM already runs fully inside the trust boundary (self-hosted Ollama, Bedrock/Azure OpenAI in the same VPC/tenant with no data leaving the account) and no cross-tenant boundary is crossed — masking adds complexity with no real boundary to protect
- Reviewing whether existing LLM-integration code already handles this correctly, use code-review-security-llm (its LLM02 step covers sensitive-disclosure code review); come here first to design the pipeline, then have that skill review the implementation
- Scrubbing secrets/credentials committed to source code or config files, use code-review-security-auth instead — this skill is about runtime data in flight, not static code
- The live incident investigation itself (which logs to pull, what changed), use incident-response, aws-incident-response, or kubernetes-troubleshooting — this skill is the data-handling layer underneath those, not a replacement for them

## Steps

1. **Classify what needs masking.** Walk the data source (log lines, metric labels, trace spans, config dumps) and list every sensitive identifier class present: pod/container/node names, cluster and account IDs, IP addresses/CIDRs, ARNs and resource IDs, internal service DNS names, tenant/customer IDs, usernames/emails, and any free-text fields that might carry PII. Treat secrets and credentials (API keys, tokens, passwords) as a separate class — see step 6.

2. **Build a reversible, deterministic mapping**, not a one-way hash. Each distinct real value gets a stable pseudonym token for the duration of the session/run (e.g. `pod-web-7f9c8d` → `POD_A1`), generated once and reused on every subsequent occurrence. Keep the mapping in local memory or a local store only — it never gets sent to the LLM, logged externally, or persisted beyond the session unless the user explicitly needs an audit trail.

3. **Mask before serialization, always.** Apply masking to the structured data (parsed JSON fields, labeled log fields) before it's flattened into a prompt string, not with a regex pass over the final prompt text — field-aware masking catches values a generic pattern misses (e.g. a customer ID sitting in a field with no recognizable format).

4. **Preserve referential structure.** The same real value must always map to the same token within a run, so the model can still reason about relationships ("these three log lines are all the same pod") without ever seeing the real identifier. Don't mask so aggressively that the model loses the ability to correlate — mask the identifier, not the fact that two events share one.

5. **Restore before showing the human.** Reverse the mapping on the LLM's response before it reaches the user, Slack, PagerDuty, or any output sink — the round trip must be invisible to the person reading the final answer. Never surface the token↔real-value mapping table itself in the output.

6. **Never round-trip secrets.** API keys, passwords, private keys, and session tokens are not masked-and-restored — drop them entirely before the data leaves the process. A masking pipeline that treats a live credential as "just another identifier to pseudonymize" still puts the real secret in an external prompt during the window before restoration; that's the exact failure this step exists to prevent.

7. **Log what was masked, not the values.** Record masking activity as categories and counts ("3 pod names, 1 account ID masked") for auditability, without writing the real-to-token mapping to any log that isn't the local in-memory store.

## Reference Material
- [OWASP Top 10 for LLM Applications — LLM02 Sensitive Information Disclosure](https://genai.owasp.org/resource/owasp-top-10-for-llm-applications-2025/) — the risk class this pipeline defends against.
- Pattern generalized from Tracer-Cloud/opensre's reversible identifier masking feature (redacts pod/cluster/account IDs before external LLM calls, restores them in the response).

## Notes
- The `kubernetes-mcp` server redacts common credential shapes but does not mask identifiers such as pod names and IP addresses. It does not replace this pipeline.
- Regex-only masking is brittle against structured sources — pair it with field-aware masking whenever the source is JSON/structured, and reserve regex for genuinely free-text fields (log messages, stack traces).
- Deterministic per-session tokenization, not random-per-call — if the same pod name maps to a different token each time it appears, cross-referencing breaks and the model's reasoning degrades.
- Masking is not a substitute for a data processing agreement with the LLM provider in a regulated environment — it reduces exposure, it doesn't replace the contractual/compliance coverage that's still required.
- If the user only needs this for one skill's workflow (e.g. log-triage), don't build a general-purpose masking framework — scope the identifier classes to what that specific data source actually contains.
