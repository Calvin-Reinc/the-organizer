from datetime import date

import pytest
from pydantic import ValidationError

from app.schemas import (
    DEFAULT_PROJECT_NAME,
    USER_OWNER,
    ExtractedActionItem,
    ExtractionResult,
    NoteExtractRequest,
)


def test_note_extract_request_defaults() -> None:
    request = NoteExtractRequest(raw_text="Call the client about the deadline.")

    assert request.note_date == date.today()
    assert request.note_type == "auto"
    assert request.project_hint is None
    assert request.existing_projects == []
    assert USER_OWNER == "Me"


def test_note_extract_request_rejects_text_over_limit() -> None:
    with pytest.raises(ValidationError) as exc_info:
        NoteExtractRequest(raw_text="x" * 8001)

    assert exc_info.value.errors()[0]["loc"] == ("raw_text",)


@pytest.mark.parametrize("raw_text", ["", "   ", "\n\t"])
def test_note_extract_request_rejects_blank_text(raw_text: str) -> None:
    with pytest.raises(ValidationError):
        NoteExtractRequest(raw_text=raw_text)


def test_extraction_result_accepts_expected_schema() -> None:
    result = ExtractionResult(
        title="Client follow-up",
        detected_note_type="meeting",
        summary="Follow up on the website quote.",
        action_items=[
            {
                "task": "Send the revised quote",
                "owner": USER_OWNER,
                "due_date": "2026-12-24",
                "raw_date_phrase": "Thursday",
                "priority": "high",
                "is_ambiguous": False,
                "source_quote": "I'll send the revised quote Thursday.",
            }
        ],
    )

    assert result.project_name == DEFAULT_PROJECT_NAME
    assert result.action_items[0].due_date == date(2026, 12, 24)
    assert result.action_items[0].owner == "Me"


def test_action_item_supports_unclear_fields() -> None:
    item = ExtractedActionItem(
        task="Improve the project scope",
        is_ambiguous=True,
        source_quote="We should probably improve the project scope.",
    )

    assert item.owner is None
    assert item.due_date is None
    assert item.raw_date_phrase is None
    assert item.priority == "medium"


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("note_type", "email"),
        ("due_date", "next Thursday"),
    ],
)
def test_invalid_literal_or_date_is_rejected(field: str, value: str) -> None:
    if field == "note_type":
        with pytest.raises(ValidationError):
            NoteExtractRequest(raw_text="A task", note_type=value)
    else:
        with pytest.raises(ValidationError):
            ExtractedActionItem(
                task="A task",
                due_date=value,
                is_ambiguous=True,
                source_quote="A task",
            )


def test_models_reject_unknown_fields() -> None:
    with pytest.raises(ValidationError):
        NoteExtractRequest(raw_text="A task", unexpected=True)
