import json
from datetime import date
from urllib import error

import pytest
from fastapi.testclient import TestClient

import app.main as main_module
import app.llm_client as llm_client
from app.schemas import ExtractionResult, NoteExtractRequest


client = TestClient(main_module.app)


@pytest.fixture(autouse=True)
def reset_extract_rate_limiter() -> None:
    main_module._reset_extract_rate_limiter()
    yield
    main_module._reset_extract_rate_limiter()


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


def test_extract_normalizes_first_person_commitment_to_me(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    output = json.dumps(
        {
            "title": "Report follow-up",
            "detected_note_type": "meeting",
            "summary": "Send the report.",
            "action_items": [
                {
                    "task": "Send the report",
                    "owner": "Me",
                    "is_ambiguous": False,
                    "source_quote": "I'll send the report.",
                }
            ],
        }
    )
    prompts: list[str] = []
    monkeypatch.setattr(
        llm_client,
        "call_llm",
        lambda prompt: prompts.append(prompt) or output,
    )

    result = llm_client.extract(NoteExtractRequest(raw_text="I'll send the report."))

    assert "Normalize first-person commitments" in prompts[0]
    assert result.action_items[0].owner == "Me"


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


def test_extract_endpoint_rejects_text_over_limit(monkeypatch: pytest.MonkeyPatch) -> None:
    called = False

    def should_not_run(payload: NoteExtractRequest) -> ExtractionResult:
        nonlocal called
        called = True
        raise AssertionError("LLM extraction should not run for oversized input")

    monkeypatch.setattr(main_module, "extract", should_not_run)

    response = client.post(
        "/api/extract",
        json={"raw_text": "x" * 8001},
    )

    assert response.status_code == 400
    assert "8000" in response.json()["detail"]
    assert called is False


def test_extract_endpoint_rate_limits_per_ip(monkeypatch: pytest.MonkeyPatch) -> None:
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

    headers = {"X-Forwarded-For": "203.0.113.10"}
    for _ in range(main_module.EXTRACT_RATE_LIMIT):
        response = client.post(
            "/api/extract",
            json={"raw_text": "Send the revised quote."},
            headers=headers,
        )
        assert response.status_code == 200

    limited_response = client.post(
        "/api/extract",
        json={"raw_text": "Send the revised quote."},
        headers=headers,
    )

    assert limited_response.status_code == 429
    assert "Please wait a minute" in limited_response.json()["detail"]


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


def test_extract_endpoint_rejects_whitespace_with_400() -> None:
    response = client.post(
        "/api/extract",
        json={"raw_text": "   ", "note_type": "meeting"},
    )

    assert response.status_code == 400
    assert "raw_text" in response.json()["detail"]


def test_extract_normalizes_invalid_and_past_due_dates(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    output = json.dumps(
        {
            "title": "Date handling",
            "detected_note_type": "meeting",
            "summary": "Review the task dates.",
            "action_items": [
                {
                    "task": "Handle impossible date",
                    "due_date": "2026-02-30",
                    "is_ambiguous": False,
                    "source_quote": "Handle it on February 30.",
                },
                {
                    "task": "Handle past date",
                    "due_date": "2026-03-01",
                    "is_ambiguous": False,
                    "source_quote": "Handle it on March 1.",
                },
                {
                    "task": "Handle unparseable date",
                    "due_date": "next whenever",
                    "is_ambiguous": False,
                    "source_quote": "Handle it next whenever.",
                },
            ],
        }
    )
    monkeypatch.setattr(llm_client, "call_llm", lambda prompt: output)

    result = llm_client.extract(
        NoteExtractRequest(
            raw_text="Handle these tasks.",
            note_date=date(2026, 3, 6),
            note_type="meeting",
        )
    )

    assert result.action_items[0].due_date is None
    assert result.action_items[0].is_ambiguous is True
    assert result.action_items[1].due_date == date(2026, 3, 1)
    assert result.action_items[1].is_ambiguous is True
    assert result.action_items[2].due_date is None
    assert result.action_items[2].is_ambiguous is True


def test_extract_endpoint_maps_malformed_output_to_502(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(llm_client, "call_llm", lambda prompt: "{bad")

    response = client.post(
        "/api/extract",
        json={"raw_text": "Send the revised quote."},
    )

    assert response.status_code == 502
    assert "Extraction failed" in response.json()["detail"]


def test_extract_accepts_zero_action_items(monkeypatch: pytest.MonkeyPatch) -> None:
    output = json.dumps(
        {
            "title": "Vague update",
            "detected_note_type": "brain_dump",
            "summary": "No concrete actions were identified.",
            "action_items": [],
        }
    )
    monkeypatch.setattr(llm_client, "call_llm", lambda prompt: output)

    result = llm_client.extract(
        NoteExtractRequest(
            raw_text="Maybe explore an idea sometime.",
            note_type="brain_dump",
        )
    )

    assert result.action_items == []
    assert "No concrete actions" in result.summary


@pytest.mark.parametrize(
    ("status_code", "message"),
    [
        (429, "quota or rate limit"),
        (401, "rejected the API key"),
    ],
)
def test_post_json_maps_provider_access_failures(
    monkeypatch: pytest.MonkeyPatch,
    status_code: int,
    message: str,
) -> None:
    def unavailable(*args, **kwargs):
        raise error.HTTPError(
            url="https://provider.example.test",
            code=status_code,
            msg="provider failure",
            hdrs=None,
            fp=None,
        )

    monkeypatch.setattr(llm_client.request, "urlopen", unavailable)

    with pytest.raises(llm_client.LLMUnavailableError, match=message):
        llm_client._post_json(
            "https://provider.example.test",
            {"Content-Type": "application/json"},
            {},
        )


def test_post_json_maps_timeout(monkeypatch: pytest.MonkeyPatch) -> None:
    def timeout(*args, **kwargs):
        raise TimeoutError

    monkeypatch.setattr(llm_client.request, "urlopen", timeout)

    with pytest.raises(llm_client.LLMUnavailableError, match="timed out"):
        llm_client._post_json(
            "https://provider.example.test",
            {"Content-Type": "application/json"},
            {},
        )
