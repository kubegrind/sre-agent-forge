---
name: incident-response
description: Run structured incident response for production infrastructure outages, covering triage, mitigation, root cause investigation, and postmortem writing for Kubernetes, cloud, and pipeline incidents. Use this whenever the user says production is down, a service is degraded, a deployment broke something, or asks for help writing an incident timeline or postmortem.
---

# Incident Response

Use this skill to run a live production incident calmly and to write it up properly afterward.

## When to Use
- User reports production down, degraded, or a specific SLO breach
- A recent deployment or infra change is suspected of causing the incident
- User needs a postmortem or incident report written after the fact
- User needs an incident timeline reconstructed from logs or alerts

## When Not to Use
- The issue is a single pod crash with no user impact, use kubernetes-troubleshooting directly instead
- The issue is a code review or pre-deployment check, this skill is for live or post incidents only
- A reported bug with no live production impact needs root-causing before a fix, use bugfix-investigation instead — that skill's understand-before-you-fix ordering is deliberately the opposite of this one's stabilize-first approach
- The incident is AWS-specific and needs deep CloudTrail/Config/CloudWatch correlation across services, use aws-incident-response for that evidence-gathering step, then bring the root cause back here for the postmortem structure
- This is a planned, deliberate failure-injection exercise rather than an unplanned incident, use chaos-engineering instead
- Authoring or fixing a runbook so an agent can automatically match and follow it next time, use runbook-automation — this skill consults a runbook once matched, that skill covers making one matchable and safe-to-automate in the first place
- Raw logs/traces are being forwarded to an external LLM for reasoning and need redaction first, use llm-data-masking to design that pipeline

## Relationship to aws-incident-response
This skill is the general triage-mitigate-postmortem framework, cloud-agnostic. aws-incident-response is the AWS-specific deep dive (CloudTrail "what changed", Config drift, cross-service CloudWatch/X-Ray correlation). For an AWS production incident: use this skill's steps 1-5 to triage and mitigate live, drop into aws-incident-response for step 2's "what changed" investigation if the cause isn't obvious, then return here for the postmortem in step 7.

## Steps

### During the incident

1. **Establish impact first, cause second.** What is broken, for whom, since when. Get this before diagnosing root cause, impact drives urgency and communication.

2. **Check recent changes.** Deployments, config changes, infra changes, and dependency updates in the last few hours are the most common cause. Ask: what changed right before this started.

3. **Stabilize before you understand.** If a recent deploy is the likely cause, roll it back first, understand root cause after service is restored. Do not chase root cause while users are impacted if a fast mitigation is available.

4. **Check the blast radius escalation path.** Is this one pod, one service, one region, or a full outage. This determines whether to page more people.

5. **Keep a timeline as you go.** Timestamp every action taken and every observation made, this becomes the postmortem later and matters for accuracy.

### After the incident

6. **Root cause investigation.** Once mitigated, dig into logs, metrics, and traces from the incident window. Distinguish the triggering event from the underlying contributing factors, most incidents have more than one contributing cause.

7. **Write the postmortem.** Structure:
   - Summary: what happened, impact, duration, in 2 to 3 sentences
   - Timeline: timestamped sequence of detection, escalation, mitigation, resolution
   - Root cause: the actual technical cause, distinguished from the trigger
   - Contributing factors: what made this worse or harder to catch (missing alert, missing test, insufficient rollout safety)
   - Action items: specific, owned, and time bound, not vague "improve monitoring"
   - What went well: genuinely note what worked, fast detection, correct rollback decision, etc

8. **Blameless framing.** Root cause and action items focus on systems and process, not individual blame. "The deploy pipeline allowed an unreviewed config change to reach production" not "someone pushed bad config."

## Output Format

During a live incident, keep responses short and action oriented, one clear next step at a time, not a wall of analysis. For a postmortem, use the full structure above as a markdown document.

## Reference Material
- Live evidence, when configured: `kubernetes-mcp` (workloads), `grafana` (metrics, logs, alerts), `argocd` and `github` (what changed). See `mcp/catalog/README.md`. All are read-only; mitigation still needs a human.
- [Google SRE Book — Managing Incidents](https://sre.google/sre-book/managing-incidents/) and [Postmortem Culture](https://sre.google/sre-book/postmortem-culture/) — official Google publication, the blameless-postmortem framing this skill follows.

## Notes
- Never suggest a destructive diagnostic step (deleting resources, force pushing) during an active incident without confirming it is safe first
- If the user has not yet said what changed recently, ask that before anything else, it is usually the fastest path to the answer
- Action items without an owner and a deadline are not action items, flag vague ones back to the user
