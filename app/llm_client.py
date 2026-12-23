import json
from datetime import date
from urllib import error, request

from pydantic import ValidationError

from app.config import settings
from app.schemas import (
    USER_OWNER,
    ExtractionResult,
    NoteExtractRequest,
)


class LLMResponseError(RuntimeError):
    pass


class LLMUnavailableError(RuntimeError):
    pass


def _build_prompt(payload: NoteExtractRequest) -> str:
    existing_projects = ", ".join(payload.existing_projects) or "none"
    project_hint = payload.project_hint or "none"
    return f"""Extract structured work items from the note below.

Rules:
- Return only a JSON object. Never return Markdown or commentary.
- The note date is {payload.note_date.isoformat()}. Resolve relative dates from this date.
- note_type must be one of: auto, meeting, voice_transcript, brain_dump.
- Return exact priority values only: low, medium, high.
- project_name: match an existing project case-insensitively when possible.
- Existing projects: {existing_projects}.
- Project hint: {project_hint}.
- Default project_name to "General / Unassigned" only when no project is clear.
- owner must be null when unclear.
- due_date must be "YYYY-MM-DD" or null. Never invent a date.
- Normalize first-person commitments such as "I'll..." or "I will..." to "{USER_OWNER}".
- Mark uncertain, conditional, suggested, or unconfirmed work as is_ambiguous=true.
- Every action item must include a verbatim source_quote copied from the raw text.
- If there are no actionable tasks, return action_items: [] and an honest summary.

Use this JSON shape:
{{
  "title": "string",
  "project_name": "string",
  "detected_note_type": "meeting" ,"voice_transcript", "brain_dump"
  "summary": "string",
  "action_items": [
    {{
      "task": "string",
      "owner": "Me",
      "due_date": "2026-03-05",
      "raw_date_phrase": "by Thursday",
      "priority": "high",
      "is_ambiguous": false,
      "source_quote": "verbatim text"
    }}
  ]
}}

Raw note:
{payload.raw_text}"""


def _post_json(url: str, headers: dict[str, str], body: dict) -> dict:
    encoded = json.dumps(body).encode("utf-8")
    http_request = request.Request(
        url,
        data=encoded,
        headers=headers,
        method="POST",
    )
    try:
        with request.urlopen(http_request, timeout=30) as response:
            return json.loads(response.read().decode("utf-8"))
    except error.HTTPError as exc:
        if exc.code in (401, 403):
            raise LLMUnavailableError("The configured AI provider rejected the API key.") from exc
        if exc.code == 429:
            raise LLMUnavailableError("The AI provider quota or rate limit was reached.") from exc
        raise LLMResponseError(f"The AI provider returned HTTP {exc.code}.") from exc
    except error.URLError as exc:
        raise LLMUnavailableError("The AI provider could not be reached.") from exc
    except TimeoutError as exc:
        raise LLMUnavailableError("The AI provider timed out.") from exc


def call_llm(prompt: str) -> str:
    provider = settings.llm_provider.lower().strip()
    if not settings.llm_api_key:
        raise LLMUnavailableError("LLM_API_KEY is not configured.")

    if provider == "gemini":
        url = (
            "https://generativelanguage.googleapis.com/v1beta/models/"
            f"{settings.llm_model}:generateContent?key={settings.llm_api_key}"
        )
        payload = {
            "contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": {
                "responseMimeType": "application/json",
            },
            
        }
        response = _post_json(
            url,
            {"Content-Type": "application/json"},
            payload,
        )
        try:
            return response["candidates"][0]["content"]["parts"][0]["text"]
        except (KeyError, IndexError, TypeError) as exc:
            raise LLMResponseError("The AI provider returned an unexpected response.") from exc

    if provider == "groq":
        url = "https://api.groq.com/openai/v1/chat/completions"
        payload = {
            "model": settings.llm_model,
            "messages": [
                {"role": "system", "content": "You extract structured JSON."},
                {"role": "user", "content": prompt},
            ],
            "response_format": {"type": "json_object"},
        }
        response = _post_json(
            url,
            {
                "Authorization": f"Bearer {settings.llm_api_key}",
                "Content-Type": "application/json",
            },
            payload,
        )
        try:
            return response["choices"][0]["message"]["content"]
        except (KeyError, IndexError, TypeError) as exc:
            raise LLMResponseError("The AI provider returned an unexpected response.") from exc

    raise LLMUnavailableError(f"Unsupported LLM provider: {provider}")


def _normalize_action_item_dates(parsed_output: object, note_date: date) -> object:
    if not isinstance(parsed_output, dict):
        return parsed_output

    action_items = parsed_output.get("action_items")
    if not isinstance(action_items, list):
        return parsed_output

    for item in action_items:
        if not isinstance(item, dict):
            continue

        due_date_value = item.get("due_date")
        if due_date_value is None:
            continue

        if not isinstance(due_date_value, str):
            item["due_date"] = None
            item["is_ambiguous"] = True
            continue

        try:
            due_date = date.fromisoformat(due_date_value)
        except ValueError:
            item["due_date"] = None
            item["is_ambiguous"] = True
            continue

        if due_date < note_date:
            item["is_ambiguous"] = True

    return parsed_output


def extract(payload: NoteExtractRequest) -> ExtractionResult:
    prompt = _build_prompt(payload)

    last_error: ValidationError | LLMResponseError | json.JSONDecodeError | None = None
    for attempt in range(2):
        try:
            
            raw_output = call_llm(prompt)

            parsed_output = json.loads(raw_output)
            parsed_output = _normalize_action_item_dates(parsed_output, payload.note_date)
            return ExtractionResult.model_validate(parsed_output)
        except (json.JSONDecodeError, ValidationError, LLMResponseError) as exc:
            last_error = exc
            if attempt == 0:
                continue
    
    raise LLMResponseError("The AI output was not valid JSON or did not match the schema.") from last_error
