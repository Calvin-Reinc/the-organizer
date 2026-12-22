from datetime import date
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator


USER_OWNER = "Me"
DEFAULT_PROJECT_NAME = "General / Unassigned"

NoteType = Literal["auto", "meeting", "voice_transcript", "brain_dump"]
Priority = Literal["low", "medium", "high"]


class StrictSchema(BaseModel):
    model_config = ConfigDict(extra="forbid")


class NoteExtractRequest(StrictSchema):
    raw_text: str = Field(min_length=1)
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
