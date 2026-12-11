"""
App settings, read once from backend/.env.

Only LLM_API_KEY is needed for the AI features. Everything else has a safe default,
so the app starts even with an empty .env file.
"""
import os
from pathlib import Path

from dotenv import load_dotenv

BACKEND_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BACKEND_DIR / ".env")


def _list(value: str) -> list[str]:
    return list(dict.fromkeys(v.strip() for v in value.split(",") if v.strip()))   # unique, order kept


class Settings:
    APP_NAME = "Food Label Claims Auditor"
    VERSION = "3.0.0"

    # Database: a single SQLite file inside backend/
    DATABASE_PATH = os.getenv("DATABASE_PATH", str(BACKEND_DIR / "foodauditor.db"))
    UPLOAD_DIR = BACKEND_DIR / "uploads"

    # Login tokens
    JWT_SECRET = os.getenv("JWT_SECRET") or "dev-only-secret-change-me"
    JWT_ALGORITHM = "HS256"
    TOKEN_EXPIRE_MINUTES = int(os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES", "1440"))

    # AI provider (any OpenAI-compatible "chat completions" API). Default: Google Gemini API free tier.
    # To switch provider (e.g. Groq), change these three lines in .env - no code changes needed.
    LLM_API_KEY = os.getenv("LLM_API_KEY", "").strip()
    LLM_BASE_URL = os.getenv("LLM_BASE_URL", "https://generativelanguage.googleapis.com/v1beta/openai").rstrip("/")
    LLM_PROVIDER_NAME = os.getenv("LLM_PROVIDER_NAME", "Gemini API")
    # Models that can look at images (tried in order). Each model has its own free quota,
    # so if one is busy or rate-limited the next one is tried.
    VISION_MODELS = _list(os.getenv("LLM_VISION_MODELS", "gemma-4-31b-it,gemini-3.5-flash,gemini-3.1-flash-lite"))
    # Models for text answers (tried in order)
    TEXT_MODELS = _list(os.getenv("LLM_TEXT_MODELS", "gemma-4-31b-it,gemini-3.1-flash-lite,gemini-3.5-flash"))
    # Gemini 3.x models always "think" before answering; keep it low so answers are fast and fit max_tokens
    LLM_REASONING_EFFORT = os.getenv("LLM_REASONING_EFFORT", "low")

    # Look up unknown barcodes on the free Open Food Facts database (needs internet)
    USE_OPENFOODFACTS = os.getenv("USE_OPENFOODFACTS", "true").lower() == "true"

    # Demo account created automatically on startup
    DEMO_EMAIL = "demo@foodauditor.com"
    DEMO_PASSWORD = "Password123!"

    @property
    def ai_enabled(self) -> bool:
        return bool(self.LLM_API_KEY)


settings = Settings()
