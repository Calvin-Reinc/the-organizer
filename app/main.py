from fastapi import FastAPI
from app.config import settings  # noqa: F401 - ensures env vars load on startup

app = FastAPI(
    title="Freelance & Project AI Organiser",
    version="0.1.0",
)


@app.get("/health")
def health_check() -> dict[str, str]:
    return {"status": "ok"}