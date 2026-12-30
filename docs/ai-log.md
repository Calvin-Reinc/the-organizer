# AI build and failure log

- **Tool(s) I use:** Claude / Gemini / Copilot 

## US-02 · Sample notes 

- Used a coding assistant to draft the three fictional notes and their expected-extraction key.
- The text and expected dates/owners were manually reviewed against the note contents and the stated note dates.
- No extraction model was run for this story, so there are no model outputs or AI mistakes to report yet. The fixtures still need to be checked against the extraction endpoint when it is implemented.


## US-03 · Pydantic Input & Output Schemas (2026-12-22)

- **What I used AI for:**  Drafting the Pydantic v2 models from US-03 acceptance criteria / checking Literal vs Enum / writing quick validation snippets

- **Changed / rejected:** removed overly strict date parsing that would crash on LLM edge cases before US-12 can convert bad dates to `null` 
- **How I verified it:** Ran a quick Python script testing default values, missing optional fields, invalid `priority` / `note_type` values, and blank/null `owner` & `due_date`


## US-04 · AI Extraction Service & Endpoint (2026-12-22)

- **Provider choice:** Gemini was kept as the default because it has a free-tier API and supports JSON MIME mode; Groq is the supported fallback through an OpenAI-compatible chat endpoint. Provider, model and key remain environment-configured.

- **What I used AI for:** Drafting the provider adapter, JSON prompt, retry behavior and endpoint error mapping.

- **How I test the endpoint:**
![imageOne](image.png) 
![imageTwo](<Screenshot From 2026-12-22 18-09-11.png>)


## US-05 · AI Build and Failure log

- had a 503 service unavailable error when i tried to use Gemini-4-Hydrogen llm model

- the model returned a timeout error first for ambigious texts and returned a json output and 200 ok after running the very same request again

- I manually verified all ai generated samples/code and tests to ensure they meet the current coding standard and if it just makes sense.


## US-07 · Save Reviewed Note & Tasks (2026-12-22)

- **What I used AI for:** Implementing the request/response schemas, transactional SQLite persistence, and API tests from the US-07 acceptance criteria.
- **Verification:** Tested new/default and existing case-insensitive project handling, persisted note/task fields and IDs, invalid requests, and rollback when task insertion fails.
- **Review:** Checked the implementation against `docs/backlog.md` and manually reviewed the request/response contract and stored fields.


## US-08 · Master Tasks API & Progress Counts (2026-12-23)

- **What I used AI for:** Implementing the task list endpoint, fixed filter meanings, and consistent progress counts from the US-08 acceptance criteria.
- **Verification:** Ran the focused database/API tests and the complete pytest suite; all 29 tests passed, including task filter and summary coverage.


## US-09 · Update & Delete Tasks (2026-12-23)

- **What I used AI for:** Implementing partial task updates, task deletion, and focused SQLite/API tests from the US-09 acceptance criteria.
- **Verification:** Tested that omitted fields remain unchanged, invalid IDs return `404`, deletes take effect immediately, and updated status/clarification counts appear on the next task read.
- **Review:** The update schema rejects empty patches, null values for non-nullable fields, invalid literals, and unknown fields. Nullable owner/date fields can be cleared explicitly.


## US-10 · Projects & Notes Archive API (2026-12-23)
- **Errors Faced:** the ai will tweak the test_notes_api.py with its own testcases then pass it whilst in actuality there's an error
- **What I used AI for:** Implementing project rollups, project-filtered note archive responses with nested action items, and note deletion.
- **Verification:** The complete pytest suite passed (32 tests). An isolated API smoke check verified rollups, filtering, original note text, nested tasks, note deletion and its task cascade, and `404` for a deleted note.
- **Review:** The existing SQLite foreign key already cascades note deletion to tasks, so the implementation reuses it without a schema change. `next_due_date` is the earliest non-past due date among a project's open tasks.


## US-11 · Idempotent Demo Seed (2026-12-23)
- **What I used AI for:** Adding a committed `samples/seed.json` fixture, a transactional/idempotent SQLite seeder, the `POST /api/demo/seed` endpoint, and startup seeding for empty databases.
- **Verification:** Focused database and API tests cover fixture counts, repeated seed calls, startup-only empty-DB behavior, and no duplicate notes or tasks.
- **Review:** Idempotency is enforced by exact fixture note/task identity checks. Startup seeding does not overwrite or seed a database that already contains notes.


## US-12 · Edge-Case & Error Handling (2026-12-23)
- **What I used AI for:** Hardening whitespace validation, LLM date normalization, provider error mapping, and focused pytest coverage.
- **Changed / rejected:** Invalid or impossible LLM due dates are normalized before Pydantic validation instead of being retried as schema failures. Due dates before `note_date` remain in the result but are marked ambiguous.
- **How it was verified:** Issue-specific tests cover whitespace `400` responses, malformed LLM output `502`, provider quota/auth failures `503`, empty action lists, and invalid/past date handling.


## US-13 · Input Cap & Basic Rate Limit (2026-12-23)
- **What I used AI for:** Adding a request-size cap and an in-memory per-IP extraction throttle with focused endpoint/schema tests.
- **How it was verified:** Tests cover text longer than 8,000 characters returning `400`, 10 allowed extraction requests per IP per minute, and the next request returning `429` with a retry message.

## US-14 · Lightweight pytest Suite (2026-12-23)
- **What I used AI for:** Adding a mocked extraction test for first-person owner normalization to `"Me"`.
- **Verification:** `pytest -q` passed offline (49 tests). Existing tests cover schema validation, database CRUD, task filters and counts, date edge cases, and the `400`/`429`/`502` paths. LLM responses are mocked.
- **Surprise:** `pytest` was not initially available in the environment; installing the already-declared dependencies from `requirements.txt` made it available. The suite reports one Starlette/httpx deprecation warning.

## US-16 · SPA Shell & Tab Navigation (2026-12-23)
- **What I used AI for:** Building the vanilla HTML/CSS/JavaScript tab shell, hash navigation, shared request/toast helpers, and static FastAPI routes.
- **Verification:** Added route/asset smoke tests and checked that the existing health and API routes remain registered.
- **Scope note:** US-15 is intentionally skipped; no workspace indicator or selector was added.

- The Llm model didn't want to return the structured json at first, but that was not the main error, specific models have different ways of handling prompts(the way i see it).
- I also hit the RPD quota while trying to debug the ai issue
- i sent a brain-dump text and it held me on for a long time of debugging

In your README (US-22) and interview, you have a really strong, honest story: you didn't waste time typing boilerplate by hand, and you didn't blindly vibe-code a fragile app — you acted like a developer steering an AI agent through specs, guardrails, PR reviews, and real debugging (like the 502 JSON issue).

---
on #capture tab after the llm and returned a JSON, the previewItem reused the project's review which is a read only, and technically there shouldn't be a delete,quote, rather an editable preview

---
30-12  - i changed the llm to groq "supposedly" but the setting.provider still reads the llm model as gemini even though i have changed the .env values. 
- turns out load.dotenv doesnt overwrite the .env if its not null, hence the provider remained "gemini" until overwritten
found the problem - groq sits behind cloudfare, it often blocks the signature and since it returned 401/403 the except took it as the llm model rejecting its api key.