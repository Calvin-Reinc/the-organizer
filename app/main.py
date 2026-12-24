from collections import deque
from pathlib import Path
from threading import Lock
from time import monotonic

from fastapi import FastAPI, HTTPException, Query, Request, Response
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from contextlib import asynccontextmanager
from typing import Literal
from app.config import settings  # noqa: F401 - ensures env vars load on startup
from app.database import (
    create_note,
    auto_seed_demo_if_empty,
    delete_note,
    delete_task,
    get_tasks,
    init_db,
    list_notes,
    list_projects,
    seed_demo_data,
    update_task,
)
from app.llm_client import (
    LLMResponseError,
    LLMUnavailableError,
    extract,
)
from app.schemas import (
    ExtractionResult,
    MAX_RAW_TEXT_LENGTH,
    NoteListResponse,
    NoteExtractRequest,
    ProjectListResponse,
    SaveNoteRequest,
    SaveNoteResponse,
    DemoSeedResponse,
    TaskItem,
    TaskListResponse,
    TaskUpdateRequest,
)


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    auto_seed_demo_if_empty()
    yield


app = FastAPI(
    title="Freelance & Project AI Organiser",
    version="0.1.0",
    lifespan=lifespan,
)

static_dir = Path(__file__).resolve().parent / "static"
app.mount("/static", StaticFiles(directory=static_dir), name="static")

EXTRACT_RATE_LIMIT = 10
EXTRACT_RATE_WINDOW_SECONDS = 60
_extract_requests: dict[str, deque[float]] = {}
_extract_rate_lock = Lock()


def _extract_client_ip(request: Request) -> str:
    forwarded_for = request.headers.get("x-forwarded-for")
    if forwarded_for:
        return forwarded_for.split(",", 1)[0].strip()
    if request.client:
        return request.client.host
    return "unknown"


def _check_extract_rate_limit(request: Request) -> None:
    ip_address = _extract_client_ip(request)
    now = monotonic()

    with _extract_rate_lock:
        timestamps = _extract_requests.setdefault(ip_address, deque())
        while timestamps and now - timestamps[0] >= EXTRACT_RATE_WINDOW_SECONDS:
            timestamps.popleft()

        if len(timestamps) >= EXTRACT_RATE_LIMIT:
            raise HTTPException(
                status_code=429,
                detail="Too many extraction requests. Please wait a minute and try again.",
            )

        timestamps.append(now)


def _reset_extract_rate_limiter() -> None:
    with _extract_rate_lock:
        _extract_requests.clear()


@app.get("/", include_in_schema=False)
def serve_spa() -> FileResponse:
    return FileResponse(static_dir / "index.html")


@app.exception_handler(RequestValidationError)
async def request_validation_handler(request, exc: RequestValidationError):
    errors = exc.errors()
    blank_text_error = any(
        error.get("loc", ())[-1:] == ("raw_text",)
        and "raw_text must not be empty or whitespace"
        in str(getattr(error.get("ctx", {}).get("error"), "args", ""))
        for error in errors
    )
    if blank_text_error:
        return JSONResponse(
            status_code=400,
            content={"detail": "raw_text must not be empty or whitespace"},
        )
    text_too_long_error = any(
        error.get("loc", ())[-1:] == ("raw_text",)
        and error.get("ctx", {}).get("max_length") == MAX_RAW_TEXT_LENGTH
        for error in errors
    )
    if text_too_long_error:
        return JSONResponse(
            status_code=400,
            content={
                "detail": f"raw_text must be {MAX_RAW_TEXT_LENGTH} characters or fewer"
            },
        )
    return JSONResponse(
        status_code=422,
        content={"detail": jsonable_encoder(errors)},
    )


@app.get("/health")
def health_check() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/api/extract", response_model=ExtractionResult)
def extract_note(request: Request, payload: NoteExtractRequest) -> ExtractionResult:
    _check_extract_rate_limit(request)
    try:
        return extract(payload)
    except LLMUnavailableError as exc:
        raise HTTPException(status_code=503, detail=f"Extraction unavailable: {exc}") from exc
    except LLMResponseError as exc:
        raise HTTPException(status_code=502, detail=f"Extraction failed: {exc}") from exc


@app.post("/api/notes", response_model=SaveNoteResponse, status_code=201)
def save_reviewed_note(payload: SaveNoteRequest) -> SaveNoteResponse:
    return create_note(payload)


@app.post("/api/demo/seed", response_model=DemoSeedResponse)
def seed_demo() -> DemoSeedResponse:
    return seed_demo_data()


@app.get("/api/projects", response_model=ProjectListResponse)
def get_project_list() -> ProjectListResponse:
    return list_projects()


@app.get("/api/notes", response_model=NoteListResponse)
def get_note_list(
    project_id: int | None = Query(default=None, ge=1),
) -> NoteListResponse:
    return list_notes(project_id=project_id)


@app.delete("/api/notes/{note_id}", status_code=204)
def remove_note(note_id: int) -> Response:
    if not delete_note(note_id):
        raise HTTPException(status_code=404, detail="Note not found")
    return Response(status_code=204)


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


@app.patch("/api/tasks/{task_id}", response_model=TaskItem)
def patch_task(task_id: int, payload: TaskUpdateRequest) -> TaskItem:
    if payload.project_id is not None and not any(
        project.id == payload.project_id for project in list_projects().projects
    ):
        raise HTTPException(status_code=404, detail="Project not found")
    task = update_task(task_id, payload)
    if task is None:
        raise HTTPException(status_code=404, detail="Task not found")
    return task


@app.delete("/api/tasks/{task_id}", status_code=204)
def remove_task(task_id: int) -> Response:
    if not delete_task(task_id):
        raise HTTPException(status_code=404, detail="Task not found")
    return Response(status_code=204)