---
name: session-continuity
description: Maintain engineering continuity across Claude Code sessions, terminals, machines, and days via a persistent CLAUDE.md plus dated session-summary files. Use at the start of every session to recover prior context before coding, when the user says "continue yesterday's work" / "continue from previous session" / "start where we stopped", and at the end of a session to record what happened for the next one.
---

# Session Continuity

Use this skill so a new Claude Code session — new day, new machine, new terminal, WSL vs native — can recover the previous engineering context from the repo itself instead of the user re-explaining it.

## When to Use
- Start of any session in a project that has (or should have) a `CLAUDE.md` and `docs/claude-sessions/` history
- User says "continue yesterday's work", "continue from previous session", "start where we stopped", or similar
- End of a session with non-trivial work, to record continuity for the next session
- Mid-session, right after an important architecture decision, infra change, or blocker — update docs then, not only at the end

## When Not to Use
- One-off, single-turn questions with no follow-on work to hand off
- Writing the actual postmortem for a live incident — use incident-response's postmortem structure for that; this skill's session summary is about engineering work continuity, not incident records
- As a place to store project purpose, architecture, or conventions long-term — that's `CLAUDE.md` itself (see Steps); this skill is about the process of maintaining and recovering it, not a substitute for it

## Steps

1. **At session start, recover context before coding.** Read `CLAUDE.md` if present, read `docs/claude-sessions/INDEX.md` to see the date-ordered list of past sessions, open the most recent one (or ones relevant to the current ask), then check current git status, branch, and recent log. Do this before making any change, even if the user hasn't asked to "continue" — silent context loss is the failure mode this skill exists to prevent.

2. **Treat old notes as context, not truth.** Verify anything load-bearing (a described blocker, an in-progress file, an infra state) against the current repo before acting on it. If the notes and the repo disagree, say so explicitly and follow the repo — file a corrected note rather than silently trusting either source.

3. **On explicit "continue" requests, report a recovery summary before acting.** Use this shape:
   ```
   Previous objective:
   Current status:
   Completed:
   Remaining:
   Current branch:
   Uncommitted changes:
   Blockers:
   Recommended next action:
   ```
   Then proceed — don't make the user repeat information already in `CLAUDE.md` or the last session file.

4. **Maintain `CLAUDE.md` as long-term project memory.** Update it when architecture, stack, infra, conventions, or current objectives change — not just at session end. Never put secrets, tokens, or credentials in it. It should stay current, not grow as a changelog (that's what session files and git history are for).

5. **Update the current session file as work happens**, not reconstructed from memory at the end. Decisions, blockers, and notable command results get written down when they occur.

6. **Before ending a session with non-trivial work, write or update the session summary** at `docs/claude-sessions/YYYY-MM-DD-session.md` (create the directory if absent) covering: Date, Project, Branch, Objective, Work Completed, Files Changed, Infrastructure Changes, Commands Executed, Tests, Current Status, Problems, Decisions, Remaining Work, Exact Next Steps, Important Context for Next Session, Risks, Recommended Starting Point. "Exact Next Steps" must be concrete actions ("review Terraform plan for the networking module"), never vague ("continue development").

7. **Append one line to `docs/claude-sessions/INDEX.md`** for every session file written — this is the fast-lookup reference so a new session doesn't have to open every dated file to know what happened when:
   ```
   | Date | Objective | Status | Session file |
   |------|-----------|--------|--------------|
   | YYYY-MM-DD | one-line objective | done / in-progress / blocked | [YYYY-MM-DD-session.md](YYYY-MM-DD-session.md) |
   ```
   Newest entry at the bottom (or top — pick one and stay consistent within a project). If two sessions land on the same date, add both rows rather than overwriting.

8. **Never assume solo occupancy.** Multiple sessions may touch the same repo. Before overwriting `CLAUDE.md` or a session file, check current git state; if unexpected changes appear, stop and explain rather than clobbering them.

9. **Don't commit automatically.** Only commit when the user explicitly asks, or the project's own instructions explicitly allow it — this skill governs documentation, not git authority.

## Reference Material
- Pattern generalized from a user-provided "Persistent Work Continuity" instruction set for this repo.
- `docs/architecture.md`, `docs/daily-usage.md` — existing long-lived project docs this skill's `CLAUDE.md` step should stay consistent with rather than duplicate.

## Notes
- A stale `CLAUDE.md` that no longer matches the repo is worse than none — it produces confident wrong assumptions instead of an honest "let me check." Verify before relying on it (Step 2).
- Keep `CLAUDE.md` and session files in prose/markdown, not as a dumping ground for full command output or logs — summarize, link, or reference instead.
- If `CLAUDE.md` or `docs/claude-sessions/` don't exist yet in a project, that's a signal to create them (with the user's go-ahead), not to skip this skill.
- `INDEX.md` is a lookup table, not a duplicate of session content — one row per session, no prose. If it drifts out of sync with the actual files present, rebuild it from the file list rather than trusting stale rows.
