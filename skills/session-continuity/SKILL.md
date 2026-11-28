---
name: session-continuity
description: Maintain engineering continuity across Claude Code sessions, terminals, machines, and days via a persistent CLAUDE.md plus dated session-summary files. Use at the start of every session to recover prior context before coding, when the user says "continue yesterday's work" / "continue from previous session" / "start where we stopped", and at the end of a session to record what happened for the next one.
---

# Session Continuity

Recover and record engineering context in the repository so a new session can continue.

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

1. **Recover context before coding.** Read `CLAUDE.md`, then `docs/claude-sessions/INDEX.md`, then the latest relevant session file. Check git status, branch and recent log. Do this even if the user did not say "continue".

2. **Verify old notes.** Check anything important against the repository. If they disagree, say so, follow the repository, and correct the note.

3. **On "continue" requests, report before acting:**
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

4. **Keep `CLAUDE.md` current.** Update it when architecture, stack, infrastructure, conventions or objectives change. It is not a changelog. Never store secrets in it.

5. **Record decisions, blockers and notable results as they happen**, not from memory at the end.

6. **Write `docs/claude-sessions/YYYY-MM-DD-session.md`** before ending non-trivial work: Date, Project, Branch, Objective, Work Completed, Files Changed, Infrastructure Changes, Commands Executed, Tests, Current Status, Problems, Decisions, Remaining Work, Exact Next Steps, Important Context for Next Session, Risks, Recommended Starting Point. Next steps must be concrete ("review Terraform plan for the networking module").

7. **Add one row per session to `docs/claude-sessions/INDEX.md`:**
   ```
   | Date | Objective | Status | Session file |
   |------|-----------|--------|--------------|
   | YYYY-MM-DD | one-line objective | done / in-progress / blocked | [YYYY-MM-DD-session.md](YYYY-MM-DD-session.md) |
   ```
   Keep one sort order. Two sessions on one date get two rows.

8. **Expect other sessions.** Check git state before overwriting `CLAUDE.md` or a session file. If there are unexpected changes, stop and explain.

9. **Do not commit automatically.** Commit only when the user asks or the project's instructions allow it.

## Notes
- Keep `CLAUDE.md` and session files in prose/markdown, not as a dumping ground for full command output or logs — summarize, link, or reference instead.
- If `CLAUDE.md` or `docs/claude-sessions/` don't exist yet in a project, that's a signal to create them (with the user's go-ahead), not to skip this skill.
- `INDEX.md` is a lookup table, not a duplicate of session content — one row per session, no prose. If it drifts out of sync with the actual files present, rebuild it from the file list rather than trusting stale rows.
