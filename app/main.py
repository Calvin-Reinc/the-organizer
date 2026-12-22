from fastapi import FastAPI, HTTPException
from app.config import settings  # noqa: F401 - ensures env vars load on startup
from app.llm_client import (
    LLMResponseError,
    LLMUnavailableError,
    extract,
)
from app.schemas import ExtractionResult, NoteExtractRequest

app = FastAPI(
    title="Freelance & Project AI Organiser",
    version="0.1.0",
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