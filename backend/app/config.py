"""Application settings: the only reader of configuration (PLAN.md §5)."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

# app/config.py → app/ → backend/ → project root
PROJECT_ROOT = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    """Values come from the environment, then `<project root>/.env`.

    pydantic-settings does not export .env values to os.environ, so code that
    needs a value gets it passed in from here.
    """

    model_config = SettingsConfigDict(
        env_file=PROJECT_ROOT / ".env", env_file_encoding="utf-8", extra="ignore"
    )

    openrouter_api_key: str = ""
    massive_api_key: str = ""
    massive_plan: str = "free"
    massive_poll_interval: float = 15.0
    llm_mock: bool = False
    llm_model: str = "openrouter/openai/gpt-oss-120b"
    db_path: str = ""

    @property
    def database_file(self) -> Path:
        """SQLite file location; defaults to <project root>/db/finally.db."""
        return Path(self.db_path) if self.db_path.strip() else PROJECT_ROOT / "db" / "finally.db"


@lru_cache
def get_settings() -> Settings:
    return Settings()
