import json
from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parents[2]
ENV_FILE = BACKEND_DIR / ".env"


class Settings(BaseSettings):
    """Cấu hình trung tâm nạp từ backend/.env theo NFR-08 và TR-09."""

    model_config = SettingsConfigDict(
        env_file=ENV_FILE,
        env_file_encoding="utf-8",
        case_sensitive=True,
        extra="ignore",
    )

    APP_NAME: str = "Refurbished Device Lifecycle & Inspection API"
    APP_VERSION: str = "1.0.0"
    APP_ENV: Literal["development", "test", "staging", "production"] = "development"
    DEBUG: bool = True
    API_V1_PREFIX: str = "/api/v1"

    DATABASE_URL: str = (
        "postgresql+psycopg2://admin:adminpassword@localhost:5432/device_lifecycle_db"
    )

    JWT_SECRET_KEY: str = "change-me-generate-a-random-64-char-hex-secret"
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = Field(default=480, ge=5)

    CORS_ORIGINS: list[str] = Field(
        default_factory=lambda: ["http://localhost:5173", "http://127.0.0.1:5173"]
    )
    UPLOAD_DIR: str = "uploads"
    PUBLIC_TRACE_BASE_URL: str = "http://localhost:5173/trace"

    LLM_PROVIDER: Literal["openai", "gemini"] = "openai"
    LLM_MODEL: str = "gpt-4o-mini"
    LLM_TIMEOUT_SECONDS: float = Field(default=5.0, gt=0.0, le=5.0)
    OPENAI_API_KEY: str = ""
    GEMINI_API_KEY: str = ""

    @field_validator("CORS_ORIGINS", mode="before")
    @classmethod
    def parse_cors_origins(cls, value: str | list[str]) -> list[str]:
        if isinstance(value, str):
            stripped = value.strip()
            if not stripped:
                return []
            if stripped.startswith("["):
                parsed = json.loads(stripped)
                return [str(item).strip() for item in parsed if str(item).strip()]
            return [item.strip() for item in stripped.split(",") if item.strip()]
        return value

    @property
    def upload_path(self) -> Path:
        raw = Path(self.UPLOAD_DIR)
        return raw if raw.is_absolute() else BACKEND_DIR / raw


@lru_cache
def get_settings() -> Settings:
    """Trả về singleton Settings để dùng chung toàn ứng dụng."""
    return Settings()


settings = get_settings()
