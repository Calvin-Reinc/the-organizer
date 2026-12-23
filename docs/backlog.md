# Product Backlog — Freelance & Project AI Organiser

**Role application:** Junior Developer — The Innoverse
**Closing date:** Friday, 8 January 2027 (target submission: Wednesday, 6 January 2027)
**Target effort:** `Must` stories total ~8 hours, `Should` adds ~1 hour and `Could` ~0.3 hours (~9.2 hours in all). The brief's 6–8 hours is guidance, and these estimates are optimistic, so plan for roughly 10–12 hours in reality. If time runs short, cut `Could` and `Should` items first.
**Stack:** FastAPI · Pydantic v2 · SQLite · free-tier LLM API (provider and model set by env vars) · single-page 4-tab UI served by FastAPI
**Deployment:** live public URL (Render / Railway / Fly.io)

> This file is the source of truth for scope. `create_issues_and_board.py` reads it to create one GitHub issue per story and a Kanban board. After the issues exist, the board tracks status. This file defines scope only.

---

## Delivery Approach

- **Backend and AI first.** Increments 1–3 build and verify the whole API (via FastAPI `/docs` and pytest) before any UI is built. The riskiest part, LLM extraction quality, is tested first.
- **One increment = one sprint = one GitHub milestone.** Each ends with working, committed software.
- **MoSCoW priorities:** `Must` (core MVP) · `Should` (high value for the live demo) · `Could` (only if time allows) · `Won't` (explicitly out of scope for v1, listed at the bottom).
- **Git workflow:** `main` is always runnable. One short-lived branch per story (`feature/us-04-...`), one pull request per story (`Closes #N`), and a tag at the end of each increment (`v0.1-inc1`, ...).
- **Privacy rule:** free-tier LLM providers may use prompts to improve their products, and the repo is public. All sample data is fictional, and the live UI warns users not to enter confidential information.

### Definition of Done (applies to every story)

- Runs cleanly with no unhandled errors.
- No secrets committed (`.env` ignored, `.env.example` updated).
- Edge cases for the story are tried (and covered by a test where practical).
- Committed on a branch with a clear message, merged to `main` through a PR.
- Anything surprising (especially AI mistakes) is noted in `docs/ai-log.md`.

---

## Increment Overview

| Increment | Focus | Time (Must + Should) | Target date | Milestone |
| :--- | :--- | :---: | :---: | :--- |
| **1** | Setup, samples and AI extraction | ~2.0 hrs | Tue 22 Dec 2026 | `POST /api/extract` returns validated JSON in `/docs` |
| **2** | SQLite persistence and full REST API | ~2.2 hrs | Sat 26 Dec 2026 | Full CRUD, filters and rollups working in `/docs` |
| **3** | Backend hardening, tests and live safety | ~1.0 hr | Tue 29 Dec 2026 | Edge cases, key-protection limits and pytest passing |
| **4** | Single-page 4-tab UI | ~2.2 hrs | Sat 2 Jan 2027 | Capture → Tasks → Projects → Notes working in the browser |
| **5** | Live deploy, README and submission | ~1.5 hrs | Tue 5 Jan 2027 | Public URL live, honest README, ready to submit |

Buffer: Wed 6 – Thu 7 Jan. Submit by Wed 6 Jan if possible. The deadline is Fri 8 Jan.

---

## Increment 1 — Setup, Samples & AI Extraction (Backend Core)

**Milestone goal:** `POST /api/extract` turns each of the three sample notes into validated JSON, checked through Swagger (`/docs`).
**Target date:** 2026-12-22

### US-01 · Repo & FastAPI Skeleton

**Priority:** `Must` · **Estimate:** `15m` · **Area:** `setup` · **Depends on:** —

*As a developer,* I want a clean FastAPI project with environment-variable handling and a health endpoint, *so that* secrets stay safe and deployment checks can confirm the server is running.

**Acceptance Criteria:**
- [ ] Folder structure includes `app/`, `samples/`, `tests/`, `docs/`, `requirements.txt`, `.env.example` and `.gitignore` (ignoring `.env`, `*.db` and `.venv/`).
- [ ] `.env.example` lists `LLM_PROVIDER`, `LLM_MODEL` and `LLM_API_KEY` with placeholder values only, and `.env` is confirmed ignored before the first commit.
- [ ] `uvicorn app.main:app --reload` starts without errors.
- [ ] `GET /health` returns `{"status": "ok"}`.

### US-02 · Three Realistic Sample Notes

**Priority:** `Must` · **Estimate:** `25m` · **Area:** `data` · **Depends on:** US-01

*As a developer,* I want three distinct messy sample notes committed in `/samples/`, *so that* I can test edge cases repeatably and satisfy the brief's requirement.

**Acceptance Criteria:**
- [ ] `samples/01_client_meeting.txt`: a freelance client meeting with multiple owners and deadlines.
- [ ] `samples/02_voice_transcript.txt`: a rambling voice-note transcript with filler words and relative dates (e.g. "next Thursday").
- [ ] `samples/03_ambiguous_braindump.txt`: a vague project brain dump with missing owners, missing dates and uncertain scope.
- [ ] All content is fictional, with no real client, company or personal details.
- [ ] `samples/README.md` states, for each file, what a correct extraction should contain (owners, resolved dates, items that should be flagged ambiguous), so the AI's output can be checked against a known answer.

### US-03 · Pydantic Input & Output Schemas

**Priority:** `Must` · **Estimate:** `25m` · **Area:** `backend` · **Depends on:** US-01

*As a backend developer,* I want strict Pydantic v2 schemas for extraction requests and responses, *so that* AI outputs are predictable and missing details are handled safely.

**Acceptance Criteria:**
- [ ] `NoteExtractRequest` accepts `raw_text`, `note_date` (defaults to today), `note_type` (`auto` | `meeting` | `voice_transcript` | `brain_dump`), optional `project_hint` and optional `existing_projects`.
- [ ] `ExtractedActionItem` includes `task`, `owner` (`str | None`), `due_date` (`YYYY-MM-DD | None`), `raw_date_phrase` (`str | None`), `priority` (`low` | `medium` | `high`), `is_ambiguous` (`bool`) and `source_quote` (`str`).
- [ ] `ExtractionResult` includes `title`, `project_name` (defaults to `"General / Unassigned"`), `detected_note_type`, `summary` and `action_items`.
- [ ] A single constant defines the owner value for the user themselves (`"Me"`), used by the prompt and by the "My Tasks" / "Waiting on Others" filters.

### US-04 · AI Extraction Service & Endpoint (`POST /api/extract`)

**Priority:** `Must` · **Estimate:** `40m` · **Area:** `ai` · **Depends on:** US-02, US-03

*As a freelancer,* I want to send messy text to an API endpoint and receive a short summary plus structured action items, *so that* I can review them before saving.

**Acceptance Criteria:**
- [ ] All LLM access lives in `app/llm_client.py`, with provider and model read from env vars and one `extract()` function, so it can be mocked in tests and swapped between providers (e.g. Gemini and Groq).
- [ ] `LLM_API_KEY` comes from environment variables and is never hardcoded.
- [ ] The prompt passes `note_date` so relative dates resolve correctly, and never invents a date when none exists.
- [ ] `owner` and `due_date` are `null` when unclear. Vague ideas and unconfirmed scope are marked `is_ambiguous=true`. First-person owners ("I'll...") are normalised to `"Me"`.
- [ ] Every task includes a verbatim `source_quote` so the user can verify the AI's work.
- [ ] The model is asked for structured JSON. Output is validated against the schema, with one retry on malformed output.
- [ ] Tested successfully against all three files in `/samples/` via `/docs` and compared with `samples/README.md`.

### US-05 · AI Build & Failure Log

**Priority:** `Must` · **Estimate:** `15m` · **Area:** `docs` · **Depends on:** US-04

*As an applicant,* I want to keep a running record of how I used AI to build this and of at least one real mistake the AI made, *so that* my README has concrete, honest material instead of reconstructed memories.

**Acceptance Criteria:**
- [ ] `docs/ai-log.md` is started in Increment 1 and updated throughout the build with the tools used, what they were used for, and what was accepted or rejected.
- [ ] At least one failure is documented end to end: raw input → wrong AI output → prompt or schema change → improved output.
- [ ] The log notes how the AI's work was checked (tests, samples, manual review).

---

## Increment 2 — SQLite Persistence & Full REST API

**Milestone goal:** projects, notes and tasks persist in SQLite, and the full REST API (CRUD, filters, rollups) works in `/docs`.
**Target date:** 2026-12-26

### US-06 · SQLite Schema & Auto-Initialisation

**Priority:** `Must` · **Estimate:** `25m` · **Area:** `backend` · **Depends on:** US-03

*As a user,* I want projects, notes and tasks saved automatically in SQLite, *so that* the app runs cleanly locally and on fresh cloud restarts with no manual DB setup.

**Acceptance Criteria:**
- [ ] Tables `projects`, `notes` and `tasks` exist (`Project 1→N Notes`, `Note 1→N Tasks`, `Task N→1 Project`).
- [ ] The schema is created automatically on FastAPI startup.
- [ ] Deleting a note removes its tasks (cascade or explicit).

### US-07 · Save Reviewed Note & Tasks (`POST /api/notes`)

**Priority:** `Must` · **Estimate:** `30m` · **Area:** `backend` · **Depends on:** US-04, US-06

*As a freelancer,* I want to save a reviewed and edited extraction result, *so that* only accurate summaries and action items enter my organiser.

**Acceptance Criteria:**
- [ ] Matches an existing project name (case-insensitive) or creates it, and defaults to `"General / Unassigned"` when blank.
- [ ] Saves the original `raw_text`, `summary`, `title`, `note_date`, `note_type` and the linked tasks in a single transaction.
- [ ] Returns the created note and task IDs.

### US-08 · Master Tasks API & Progress Counts (`GET /api/tasks`)

**Priority:** `Must` · **Estimate:** `25m` · **Area:** `backend` · **Depends on:** US-07

*As a freelancer,* I want one endpoint returning action items across all notes with filters and progress metrics, *so that* I can see what is due, what is done, and what I am waiting on.

**Acceptance Criteria:**
- [ ] Supports filters `status` (`open` | `done`), `project_id`, `owner_filter` (`me` | `waiting_on` | `unassigned`), `is_ambiguous` and `due_state` (`overdue` | `upcoming` | `no_date`).
- [ ] Filter meanings are fixed and documented: `me` = owner is `"Me"`; `waiting_on` = owner is set and is not `"Me"`; `unassigned` = owner is null; `overdue` = open with a due date before today.
- [ ] "Needs clarification" is defined as `is_ambiguous = true` or owner is null, and the same definition is used in every count.
- [ ] Returns `tasks` (including `project_name`, `note_title`, `source_quote`, `raw_date_phrase`) plus `summary` counts (`total`, `done`, `open`, `overdue`, `waiting_on`, `needs_clarification`).

### US-09 · Update & Delete Tasks (`PATCH /api/tasks/{id}`, `DELETE /api/tasks/{id}`)

**Priority:** `Must` · **Estimate:** `20m` · **Area:** `backend` · **Depends on:** US-08

*As a freelancer,* I want to check off tasks, fill in missing owners and dates, resolve ambiguities, edit priority, or delete items, *so that* my task list stays accurate.

**Acceptance Criteria:**
- [ ] Partial updates preserve untouched fields.
- [ ] Returns `404` for invalid IDs.
- [ ] Updated counts reflect immediately on the next read.

### US-10 · Projects & Notes Archive API

**Priority:** `Must` · **Estimate:** `20m` · **Area:** `backend` · **Depends on:** US-07

*As a freelancer,* I want rollup stats per project and access to past notes, *so that* I can separate client work from personal projects and trace every task back to its source note.

**Acceptance Criteria:**
- [ ] `GET /api/projects` returns each project with `total_tasks`, `done_tasks`, `open_tasks`, `needs_clarification_count`, `note_count` and `next_due_date`.
- [ ] `GET /api/notes` returns notes (filterable by `project_id`) with nested action items and the original text.
- [ ] `DELETE /api/notes/{id}` cleanly deletes the note and its linked tasks.

### US-11 · Idempotent Demo Seed (`POST /api/demo/seed`)

**Priority:** `Must` · **Estimate:** `15m` · **Area:** `backend` · **Depends on:** US-07

*As a reviewer opening the live link,* I want pre-populated sample freelance data available immediately, *so that* I can explore every tab without typing notes first.

**Acceptance Criteria:**
- [ ] Loads the three sample notes and their tasks from a committed fixture file (`samples/seed.json`), with no LLM call needed.
- [ ] Triggering it multiple times never creates duplicates.
- [ ] Auto-seeds on startup when the DB is empty (essential for free-tier hosts with ephemeral disks).

---

## Increment 3 — Backend Hardening, Live Safety & Tests

**Milestone goal:** the API handles bad input and LLM failures gracefully, protects the free-tier key, and has a passing offline test suite.
**Target date:** 2026-12-29

### US-12 · Edge-Case & Error Handling

**Priority:** `Must` · **Estimate:** `25m` · **Area:** `backend` · **Depends on:** US-04, US-07

*As a user,* I want clear error messages instead of crashes on unusual inputs or LLM failures, *so that* the app feels reliable.

**Acceptance Criteria:**
- [ ] Empty or whitespace input returns `400` with a clear message.
- [ ] Notes with zero actionable tasks succeed with `action_items: []` and an honest summary.
- [ ] Malformed LLM JSON, a timeout or a quota error returns `502`/`503` with a friendly message.
- [ ] An unparseable or impossible date from the LLM becomes `null` and the task is flagged ambiguous. A due date earlier than `note_date` is kept but flagged ambiguous.

### US-13 · Input Cap & Basic Rate Limit for Live URL

**Priority:** `Must` · **Estimate:** `15m` · **Area:** `backend` · **Depends on:** US-04

*As the project owner hosting a public URL,* I want sensible input length caps and simple rate limiting on `POST /api/extract`, *so that* my free-tier LLM API key isn't accidentally drained.

**Acceptance Criteria:**
- [x] Rejects text over a set limit (e.g. 8,000 characters) with `400`.
- [x] A lightweight in-memory per-IP rate limit returns `429` with a friendly retry message.

### US-14 · Lightweight `pytest` Suite

**Priority:** `Should` · **Estimate:** `20m` · **Area:** `test` · **Depends on:** US-09, US-12

*As a developer,* I want fast automated backend tests with the LLM mocked, *so that* I can verify schemas, DB CRUD, filters and error paths safely.

**Acceptance Criteria:**
- [ ] `pytest` runs offline and passes.
- [ ] Covers schema validation, task filters and counts, first-person owner handling, date edge cases, and the `400`/`429`/`502` error paths.

### US-15 · Demo Workspace Switcher (Isolation, Not Auth)

**Priority:** `Could` · **Estimate:** `20m` · **Area:** `backend` · **Depends on:** US-06

*As a reviewer testing the live link,* I want an optional isolated workspace name (no password login), *so that* my test notes don't mix with another reviewer's notes.

**Acceptance Criteria:**
- [ ] An `X-Workspace-Id` header or query param scopes projects, notes and tasks (defaults to `"demo"`).
- [ ] Clearly labelled in the UI and README as testing workspace isolation, NOT password-protected authentication.
- [ ] Note: this touches every query. If adopted, build it before US-07, not after. Otherwise leave it in "future improvements".

---

## Increment 4 — Single-Page 4-Tab UI (Wired to API)

**Milestone goal:** the whole workflow (Capture, Tasks, Projects, Notes) works in the browser against the real API.
**Target date:** 2027-01-02

### US-16 · SPA Shell & Tab Navigation

**Priority:** `Must` · **Estimate:** `20m` · **Area:** `frontend` · **Depends on:** US-10

*As a user,* I want a single-page app with four tabs (**Capture**, **Tasks**, **Projects**, **Notes**), *so that* I can switch views smoothly without page reloads.

**Acceptance Criteria:**
- [ ] Served directly from FastAPI at `/`.
- [ ] Responsive layout, clear active-tab highlight and helpful empty states.
- [ ] A workspace indicator is shown if US-15 is enabled.

### US-17 · Capture Tab (Paste → Preview & Edit → Save)

**Priority:** `Must` · **Estimate:** `40m` · **Area:** `frontend` · **Depends on:** US-07, US-16

*As a freelancer,* I want to paste messy text, review the AI's extracted project, summary and tasks, edit anything wrong, and then save, *so that* mistakes don't enter my organiser.

**Acceptance Criteria:**
- [ ] Inputs: messy text box, `note_date` (defaults to today), `note_type`, and an optional project hint.
- [ ] A spinner and disabled button show during extraction, and a friendly error banner appears on failure.
- [ ] The editable preview card shows a project badge, the summary, clear action items, and "Needs Clarification" items with `raw_date_phrase` and `source_quote`.
- [ ] A visible notice says notes are sent to a third-party AI service, so users should not paste confidential information.
- [ ] **Save** persists via `POST /api/notes` and shows a confirmation with a quick jump to **Tasks**.

### US-18 · Tasks Tab (Progress Tracker & Filters)

**Priority:** `Must` · **Estimate:** `35m` · **Area:** `frontend` · **Depends on:** US-09, US-16

*As a freelancer,* I want one master task list across all notes with a progress bar and filters, *so that* I can track what is due, done, unclear, or waiting on clients.

**Acceptance Criteria:**
- [ ] A progress bar (`X / Y done`) and summary counters (`Overdue`, `Waiting on Others`, `Needs Clarification`).
- [ ] Filters: `All`, `My Tasks`, `Waiting on Others`, `Needs Clarification`, `Done`, plus a `Project` dropdown.
- [ ] A done checkbox, inline edit for owner, due date, priority and project, a delete button, and a way to view `source_quote`.

### US-19 · Projects Tab (Freelance & Personal Grouping)

**Priority:** `Must` · **Estimate:** `20m` · **Area:** `frontend` · **Depends on:** US-10, US-16

*As a freelancer,* I want progress grouped by project, *so that* I can see client projects and personal side projects separately.

**Acceptance Criteria:**
- [ ] One card per project showing a completion bar, open and unclear counts, note count and next due date.
- [ ] Clicking a project reveals its linked tasks and past note summaries.

### US-20 · Notes Archive Tab

**Priority:** `Should` · **Estimate:** `15m` · **Area:** `frontend` · **Depends on:** US-10, US-16

*As a user,* I want to browse saved notes with their action items grouped under the summary, *so that* I can review the full context of past conversations.

**Acceptance Criteria:**
- [ ] Shows the project badge, date, type, summary and task ratio (`1/3 done`).
- [ ] An expandable view shows linked tasks and the original raw text, with a delete option that asks for confirmation.

---

## Increment 5 — Live Deploy, Documentation & Submission

**Milestone goal:** a public URL anyone can test, an honest README, and a clean, leak-free repo ready to submit.
**Target date:** 2027-01-05

### US-21 · Deploy Live Public Link

**Priority:** `Must` · **Estimate:** `30m` · **Area:** `deploy` · **Depends on:** US-11, US-13, US-17, US-18, US-19

*As a reviewer,* I want to click a working live URL and test the app immediately, *so that* I don't have to install anything locally first.

**Acceptance Criteria:**
- [ ] Hosted with `PORT` bound dynamically (`0.0.0.0:$PORT`) and the LLM key and settings stored in the platform's environment variables.
- [ ] The live URL is tested end to end (cold start, sample seed, live extraction, task update, refresh).
- [ ] The local setup (clone, venv, install, run) is verified from a fresh clone as a fallback.
- [ ] The free-tier ephemeral SQLite and cold-start caveats are noted transparently in `README.md`.

### US-22 · High-Signal `README.md`

**Priority:** `Must` · **Estimate:** `30m` · **Area:** `docs` · **Depends on:** US-05, US-21

*As Dr Govender reviewing the repo,* I want a clear, honest README answering every prompt in the brief, *so that* I can assess judgement, AI usage and communication quickly.

**Acceptance Criteria:**
- [ ] Live link plus screenshots or a GIF, and the demo video link near the top if US-23 is done.
- [ ] Clear local run instructions, including `.env.example`.
- [ ] Key decisions and trade-offs (backend-first, FastAPI + SQLite, preview-before-save, which free LLM and why, workspace isolation vs real auth).
- [ ] How AI tools were used to build it (from `docs/ai-log.md`).
- [ ] One real place the AI got it wrong and what I did about it (from US-05).
- [ ] How it was tested on the three sample notes, including what still fails.
- [ ] Known limitations, privacy note about the free-tier LLM, and what I would improve with more time.

### US-23 · 3-Minute Demo Video

**Priority:** `Should` · **Estimate:** `20m` · **Area:** `docs` · **Depends on:** US-21

*As a reviewer,* I want a concise walkthrough video, *so that* I can see the end-to-end flow and the thinking in under three minutes.

**Acceptance Criteria:**
- [ ] Under 3:00, covering: messy note → AI preview and edit → Tasks progress and "Waiting on Others" filter → Projects rollup → a brief look at the prompt and the failure fix.
- [ ] Linked near the top of `README.md`.

### US-24 · Final Pre-Submission Check

**Priority:** `Must` · **Estimate:** `10m` · **Area:** `docs` · **Depends on:** US-22

*As an applicant,* I want a clean final audit before submitting the Google Form, *so that* nothing breaks or leaks.

**Acceptance Criteria:**
- [ ] The GitHub repo is public, with no API keys or secrets in files or in Git history (history searched, not just the working tree).
- [ ] `/samples/` contains all three test notes and the README renders correctly on GitHub.
- [ ] The app runs from a fresh clone using only the README steps, and the live URL works.
- [ ] CV (PDF), GitHub profile URL and mini-project link are verified and ready for the Google Form.

---

## Out of Scope / Future Improvements (`Won't` for v1)

Intentionally deferred to protect the timebox. These go in the README under "what I would improve":

- **Real audio upload / live microphone transcription** (Whisper or multimodal audio → text)
- **Duplicate and update detection** (flagging when a new note changes an existing task)
- **"Ask My Notes" Q&A / semantic search** across past client notes, with citations
- **Real password/OAuth authentication** and client portals
- **Export tasks** to CSV, Markdown or Calendar (`.ics`)
- **Persistent cloud database** (e.g. Postgres/Supabase) instead of SQLite for multi-instance production use
- **Freelance extras:** client records, time tracking, invoicing
