"""
Central configuration for ControlPlane.ai backend.
Reads from environment variables (populated from .env via python-dotenv).
"""
import os
from dotenv import load_dotenv, find_dotenv

load_dotenv(find_dotenv(usecwd=True))


def _bool(val: str, default: bool = False) -> bool:
    if val is None:
        return default
    return val.strip().lower() in ("1", "true", "yes", "on")


class Settings:
    DEMO_MODE: bool = _bool(os.getenv("DEMO_MODE"), True)
    DATABASE_URL: str = os.getenv("DATABASE_URL", "sqlite:///./controlplane.db")

    OPENAI_API_KEY: str | None = os.getenv("OPENAI_API_KEY") or None
    OPENAI_MODEL: str = os.getenv("OPENAI_MODEL", "gpt-4o-mini")
    OPENROUTER_API_KEY: str | None = os.getenv("OPENROUTER_API_KEY") or None

    CORS_ORIGINS: list[str] = [
        o.strip() for o in os.getenv(
            "CORS_ORIGINS", "http://localhost:5173,http://localhost:3000"
        ).split(",") if o.strip()
    ]
    MAX_UPLOAD_MB: int = int(os.getenv("MAX_UPLOAD_MB", "10"))
    APP_ENV: str = os.getenv("APP_ENV", "development")
    LOG_LEVEL: str = os.getenv("LOG_LEVEL", "info")

    @property
    def LIVE_MODE_AVAILABLE(self) -> bool:
        """True if a real model API key is configured, allowing LIVE mode."""
        return bool(self.OPENAI_API_KEY or self.OPENROUTER_API_KEY)


settings = Settings()
