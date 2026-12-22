# Repository Instructions

- Source of truth for scope: `backlog.md`. Only implement the specific issue requested.
- Stack: FastAPI, Pydantic v2, stdlib `sqlite3`, env-var configured free-tier LLM API, single-page UI served by FastAPI.
- Workflow: One short-lived branch per story (`feature/us-XX-...`), one PR per story referencing `Closes #N`. Do NOT push directly to `main`.
- Constants & data rules:
  - Always reuse the single shared `SELF_OWNER = "Me"` constant for first-person task ownership.
  - Never invent owners or due dates; missing/unclear values must stay `null` and vague items marked `is_ambiguous = true`.
  - In SQLite connections, always execute `PRAGMA foreign_keys = ON;`.
- Security: Never read, print, commit, or hardcode API keys or `.env` values. Use `.env.example` with placeholders only.
- Before finishing any task, list what files changed, how you verified the acceptance criteria, and any edge cases or AI mistakes worth logging in `docs/ai-log.md`.