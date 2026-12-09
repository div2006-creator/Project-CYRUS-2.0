"""Application settings and validation configuration for CYRUS 2.0."""

from functools import lru_cache
from pathlib import Path
from typing import List

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parents[2]
PROJECT_ROOT = BACKEND_DIR.parent


class Settings(BaseSettings):
    """Modular runtime configuration loaded from environment variables or .env."""

    model_config = SettingsConfigDict(
        env_file=(str(PROJECT_ROOT / ".env"), str(BACKEND_DIR / ".env")),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    APP_NAME: str = "CYRUS 2.0 — Cyber Intelligence & Unified Evidence Analysis System"
    APP_ENV: str = "development"
    API_V1_PREFIX: str = "/api/v1"

    DATABASE_URL: str = (
        "postgresql+psycopg://cyrus_user:cyrus_dev_password@127.0.0.1:5433/cyrus_forensics"
    )

    CORS_ORIGINS: str = "http://localhost:5173,http://127.0.0.1:5173"

    EVIDENCE_VAULT_DIR: str = "./storage/evidence_vault"
    REPORTS_DIR: str = "./storage/reports"
    MAX_UPLOAD_SIZE_MB: int = 50

    OLLAMA_BASE_URL: str = "http://localhost:11434"
    OLLAMA_MODEL: str = "qwen2.5:7b-instruct"
    OLLAMA_TIMEOUT_SECONDS: float = 8.0

    @field_validator("DATABASE_URL")
    @classmethod
    def validate_postgres_url(cls, value: str) -> str:
        """Enforce PostgreSQL as the primary database backend."""
        if not value.startswith(("postgresql://", "postgresql+psycopg://")):
            raise ValueError(
                "DATABASE_URL must be a PostgreSQL connection string "
                "(e.g. postgresql+psycopg://...)."
            )
        return value

    @property
    def cors_origins_list(self) -> List[str]:
        return [origin.strip() for origin in self.CORS_ORIGINS.split(",") if origin.strip()]

    @property
    def evidence_vault_path(self) -> Path:
        raw = Path(self.EVIDENCE_VAULT_DIR)
        if raw.is_absolute():
            return raw
        return (BACKEND_DIR / raw).resolve()

    @property
    def reports_path(self) -> Path:
        raw = Path(self.REPORTS_DIR)
        if raw.is_absolute():
            return raw
        return (BACKEND_DIR / raw).resolve()

    @property
    def max_upload_size_bytes(self) -> int:
        return self.MAX_UPLOAD_SIZE_MB * 1024 * 1024


@lru_cache
def get_settings() -> Settings:
    return Settings()
