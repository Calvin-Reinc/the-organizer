# Organiser: Freelance & Project AI
a small AI-powered tool to keep me organised


Messy notes in, verified tasks out. Organiser turns meeting notes, voice transcripts and brain dumps into structured project tasks, with human review before anything is saved.

**Live demo:** https://organizer-ofhj.onrender.com/

## How it works

1. Paste raw text.
2. Review the AI extraction.
3. Track tasks by owner and project.

## Run locally

Requires Python 3 and an LLM API key.

```bash
git clone <repo-url> organizer
cd organizer
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
# Set your LLM key and settings as environment variables
[create .env, use .env,example as guide]
<start-command>
```

## Deployment

Hosted on Render. The app binds to `0.0.0.0:$PORT`, and the LLM key and settings are stored as environment variables. Never commit keys.

- `main`: ongoing development
- `production`: the live release, tagged by version (e.g. `v1.0.0`)

## Limitations

- **Cold starts:** the free service sleeps after 15 minutes without traffic and takes about a minute to wake.
- **Temporary data:** SQLite data is lost on redeploy, restart or spin-down.
- **Privacy:** notes are processed by a third-party free-tier LLM. Do not enter confidential data.

## Endpoints

### Application

| Method | Endpoint | Description |
| --- | --- | --- |
| `GET` | `/` | Serves the single-page application. |
| `GET` | `/health` | Returns `{"status":"ok"}` when the service is running. |
| `GET` | `/docs` | Interactive FastAPI API documentation. |
| `GET` | `/openapi.json` | OpenAPI schema for the API. |

### API

| Method | Endpoint | Description |
| --- | --- | --- |
| `POST` | `/api/extract` | Extracts a draft note and action items from JSON containing `raw_text`. Optional fields: `note_date`, `note_type`, `project_hint`, and `existing_projects`. Raw text is limited to 8,000 characters; this endpoint is rate-limited to 10 requests per minute per client. |
| `POST` | `/api/notes` | Saves a reviewed note and its action items. Returns `201` with the created `note_id` and `task_ids`. |
| `GET` | `/api/notes` | Lists saved notes. Optional `project_id` filters notes to a project. |
| `DELETE` | `/api/notes/{note_id}` | Deletes a note and its linked tasks. Returns `204`, or `404` if the note does not exist. |
| `GET` | `/api/projects` | Lists projects with task counts, clarification counts, and next due dates. |
| `GET` | `/api/tasks` | Lists tasks. Optional filters: `status` (`open` or `done`), `project_id`, `owner_filter` (`me`, `waiting_on`, or `unassigned`), `is_ambiguous` (`true` or `false`), and `due_state` (`overdue`, `upcoming`, or `no_date`). |
| `PATCH` | `/api/tasks/{task_id}` | Partially updates a task. Accepted fields: `owner`, `due_date`, `priority`, `is_ambiguous`, `status`, and `project_id`. Returns `404` if the task or selected project does not exist. |
| `DELETE` | `/api/tasks/{task_id}` | Deletes a task. Returns `204`, or `404` if the task does not exist. |
| `POST` | `/api/demo/seed` | Seeds the database with demo data and reports the created note/task counts. |

JSON request bodies use the field names shown above. Invalid requests return a JSON `detail` error.