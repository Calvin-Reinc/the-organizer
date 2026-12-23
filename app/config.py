import os
from dataclasses import dataclass
from dotenv import load_dotenv

load_dotenv()


@dataclass(frozen=True)
class Settings:
    llm_provider: str = os.getenv("LLM_PROVIDER", "gemini")
    llm_model: str = os.getenv("LLM_MODEL", "gemini-3.5-flash-lite")
    llm_api_key: str | None = os.getenv("LLM_API_KEY")
    database_path: str = os.getenv("DATABASE_PATH", "organiser.db")


settings = Settings()