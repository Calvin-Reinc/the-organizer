from datetime import date
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


USER_OWNER = "Me"
DEFAULT_PROJECT_NAME = "General / Unassigned"

NoteType = Literal["auto", "meeting", "voice_transcript", "brain_dump"]
Priority = Literal["low", "medium", "high"]
TaskStatus = Literal["open", "done"]
OwnerFilter = Literal["me", "waiting_on", "unassigned"]
DueState = Literal["overdue", "upcoming", "no_date"]
MAX_RAW_TEXT_LENGTH = 8000


class StrictSchema(BaseModel):
    model_config = ConfigDict(extra="forbid")


class NoteExtractRequest(StrictSchema):
    raw_text: str = Field(min_length=1, max_length=MAX_RAW_TEXT_LENGTH)
    note_date: date = Field(default_factory=date.today)
    note_type: NoteType = "auto"
    project_hint: str | None = None
    existing_projects: list[str] = Field(default_factory=list)

    @field_validator("raw_text")
    @classmethod
    def raw_text_must_not_be_blank(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("raw_text must not be empty or whitespace")
        return value


class ExtractedActionItem(StrictSchema):
    task: str
    owner: str | None = None
    due_date: date | None = None
    raw_date_phrase: str | None = None
    priority: Priority = "medium"
    is_ambiguous: bool
    source_quote: str


class ExtractionResult(StrictSchema):
    title: str
    project_name: str = DEFAULT_PROJECT_NAME
    detected_note_type: NoteType
    summary: str
    action_items: list[ExtractedActionItem]


class SaveNoteRequest(StrictSchema):
    raw_text: str = Field(min_length=1)
    title: str
    project_name: str | None = None
    note_date: date = Field(default_factory=date.today)
    note_type: NoteType = "auto"
    summary: str
    action_items: list[ExtractedActionItem] = Field(default_factory=list)

    @field_validator("raw_text")
    @classmethod
    def raw_text_must_not_be_blank(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("raw_text must not be empty or whitespace")
        return value


class SaveNoteResponse(StrictSchema):
    note_id: int
    task_ids: list[int]


class DemoSeedResponse(StrictSchema):
    seeded: bool
    notes_created: int
    tasks_created: int
    note_count: int
    task_count: int


class TaskItem(StrictSchema):
    id: int
    task_id: int
    task: str
    owner: str | None
    due_date: date | None
    raw_date_phrase: str | None
    priority: Priority
    is_ambiguous: bool
    status: TaskStatus
    source_quote: str
    project_id: int
    project_name: str
    note_id: int
    note_title: str
    created_at: str
    updated_at: str


class TaskUpdateRequest(StrictSchema):
    owner: str | None = None
    due_date: date | None = None
    priority: Priority | None = None
    is_ambiguous: bool | None = None
    status: TaskStatus | None = None
    project_id: int | None = Field(default=None, ge=1)

    @model_validator(mode="after")
    def update_must_include_a_field(self) -> "TaskUpdateRequest":
        if not self.model_fields_set:
            raise ValueError("at least one task field must be provided")
        non_nullable_fields = {"priority", "is_ambiguous", "status", "project_id"}
        if any(
            field in self.model_fields_set and getattr(self, field) is None
            for field in non_nullable_fields
        ):
            raise ValueError("priority, is_ambiguous, and status cannot be null")
        return self


class TaskSummary(StrictSchema):
    total: int
    done: int
    open: int
    overdue: int
    waiting_on: int
    needs_clarification: int


class TaskListResponse(StrictSchema):
    tasks: list[TaskItem]
    summary: TaskSummary


class ProjectSummary(StrictSchema):
    id: int
    name: str
    total_tasks: int
    done_tasks: int
    open_tasks: int
    needs_clarification_count: int
    note_count: int
    next_due_date: date | None


class ProjectListResponse(StrictSchema):
    projects: list[ProjectSummary]


class NoteArchiveItem(StrictSchema):
    id: int
    project_id: int
    project_name: str
    title: str
    raw_text: str
    summary: str
    note_date: date
    note_type: NoteType
    created_at: str
    action_items: list[TaskItem]


class NoteListResponse(StrictSchema):
    notes: list[NoteArchiveItem]
