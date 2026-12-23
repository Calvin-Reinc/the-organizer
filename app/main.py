from fastapi import FastAPI, HTTPException, Query, Response
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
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


@app.exception_handler(RequestValidationError)
async def request_validation_handler(request, exc: RequestValidationError):
    errors = exc.errors()
    blank_text_error = any(
        error.get("loc", ())[-1:] == ("raw_text",)
        and error.get("ctx", {}).get("error", {}).args
        and "raw_text must not be empty or whitespace" in str(error["ctx"]["error"])
        for error in errors
    )
    if blank_text_error:
        return JSONResponse(
            status_code=400,
            content={"detail": "raw_text must not be empty or whitespace"},
        )
    return JSONResponse(
        status_code=422,
        content={"detail": jsonable_encoder(errors)},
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
    task = update_task(task_id, payload)
    if task is None:
        raise HTTPException(status_code=404, detail="Task not found")
    return task


@app.delete("/api/tasks/{task_id}", status_code=204)
def remove_task(task_id: int) -> Response:
    if not delete_task(task_id):
        raise HTTPException(status_code=404, detail="Task not found")
    return Response(status_code=204)