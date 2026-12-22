import json
from datetime import date

import pytest
from fastapi.testclient import TestClient

import app.main as main_module
import app.llm_client as llm_client
from app.schemas import ExtractionResult, NoteExtractRequest


client = TestClient(main_module.app)


def test_prompt_uses_note_date_owner_and_existing_projects() -> None:
    request = NoteExtractRequest(
        raw_text="I'll send the report next Thursday.",
        note_date=date(2026, 3, 6),
        existing_projects=["Spring launch", "Portfolio refresh"],
        project_hint="Spring launch",
    )

    prompt = llm_client._build_prompt(request)

    assert "2026-03-06" in prompt
    assert '"Me"' in prompt
    assert "Spring launch, Portfolio refresh" in prompt
    assert "verbatim source_quote" in prompt
    assert "Never invent a date" in prompt


def test_extract_retries_malformed_json(monkeypatch: pytest.MonkeyPatch) -> None:
    outputs = iter(
        [
            "{not valid json",
            json.dumps(
                {
                    "title": "Portfolio",
                    "project_name": "Portfolio refresh",
                    "detected_note_type": "brain_dump",
                    "summary": "A vague portfolio refresh idea.",
                    "action_items": [],
                }
            ),
        ]
    )
    monkeypatch.setattr(llm_client, "call_llm", lambda prompt: next(outputs))

    result = llm_client.extract(
        NoteExtractRequest(
            raw_text="Maybe the portfolio needs a refresh.",
            note_date=date(2026, 3, 6),
            note_type="brain_dump",
        )
    )

    assert result.action_items == []
    assert result.project_name == "Portfolio refresh"


def test_extract_retries_schema_mismatch(monkeypatch: pytest.MonkeyPatch) -> None:
    invalid_priority = json.dumps(
        {
            "title": "Follow-up",
            "detected_note_type": "meeting",
            "summary": "Follow up.",
            "action_items": [
                {
                    "task": "Send the report",
                    "owner": "Me",
                    "due_date": "2026-03-12",
                    "priority": "urgent",
                    "is_ambiguous": False,
                    "source_quote": "I'll send the report.",
                }
            ],
        }
    )
    valid_result = json.dumps(
        {
            "title": "Follow-up",
            "detected_note_type": "meeting",
            "summary": "Follow up.",
            "action_items": [],
        }
    )
    outputs = iter([invalid_priority, valid_result])
    monkeypatch.setattr(llm_client, "call_llm", lambda prompt: next(outputs))

    result = llm_client.extract(
        NoteExtractRequest(raw_text="I'll send the report.", note_type="meeting")
    )

    assert result.action_items == []


def test_extract_fails_after_one_retry(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(llm_client, "call_llm", lambda prompt: "{bad")

    with pytest.raises(llm_client.LLMResponseError):
        llm_client.extract(NoteExtractRequest(raw_text="A note"))


def test_extract_endpoint_returns_validated_json(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        main_module,
        "extract",
        lambda payload: ExtractionResult(
            title="Meeting follow-up",
            detected_note_type="meeting",
            summary="Send the revised quote.",
            action_items=[],
        ),
    )

    response = client.post(
        "/api/extract",
        json={"raw_text": "Send the revised quote.", "note_type": "meeting"},
    )

    assert response.status_code == 200
    assert response.json()["title"] == "Meeting follow-up"


def test_extract_endpoint_maps_provider_failure(monkeypatch: pytest.MonkeyPatch) -> None:
    def unavailable(payload: NoteExtractRequest) -> ExtractionResult:
        raise llm_client.LLMUnavailableError("The AI provider timed out.")

    monkeypatch.setattr(main_module, "extract", unavailable)

    response = client.post(
        "/api/extract",
        json={"raw_text": "Send the revised quote."},
    )

    assert response.status_code == 503
    assert "Extraction unavailable" in response.json()["detail"]
