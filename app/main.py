from fastapi import FastAPI, HTTPException, Query
from contextlib import asynccontextmanager
from typing import Literal
from app.config import settings  # noqa: F401 - ensures env vars load on startup
from app.database import create_note, get_tasks, init_db
from app.llm_client import (
    LLMResponseError,
    LLMUnavailableError,
    extract,
)
from app.schemas import (
    ExtractionResult,
    NoteExtractRequest,
    SaveNoteRequest,
    SaveNoteResponse,
    TaskListResponse,
)


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    yield


app = FastAPI(
    title="Freelance & Project AI Organiser",
    version="0.1.0",
    lifespan=lifespan,
)


@app.get("/health")
def health_check() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/api/extract", response_model=ExtractionResult)
def extract_note(payload: NoteExtractRequest) -> ExtractionResult:
    try:
        return extract(payload)
    except LLMUnavailableError as exc:
        raise HTTPException(status_code=503, detail=f"Extraction unavailable: {exc}") from exc
    except LLMResponseError as exc:
        raise HTTPException(status_code=502, detail=f"Extraction failed: {exc}") from exc


@app.post("/api/notes", response_model=SaveNoteResponse, status_code=201)
def save_reviewed_note(payload: SaveNoteRequest) -> SaveNoteResponse:
    return create_note(payload)


@app.get("/api/tasks", response_model=TaskListResponse)
def get_task_list(
    status: Literal["open", "done"] | None = None,
    project_id: int | None = Query(default=None, ge=1),
    owner_filter: Literal["me", "waiting_on", "unassigned"] | None = None,
    is_ambiguous: bool | None = None,
    due_state: Literal["overdue", "upcoming", "no_date"] | None = None,
) -> TaskListResponse:
    return get_tasks(
        status=status,
        project_id=project_id,
        owner_filter=owner_filter,
        is_ambiguous=is_ambiguous,
        due_state=due_state,
    )