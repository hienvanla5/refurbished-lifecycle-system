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
    DB_POOL_SIZE: int = Field(default=20, ge=1, le=100)
    DB_MAX_OVERFLOW: int = Field(default=20, ge=0, le=100)
    DB_POOL_TIMEOUT: int = Field(default=30, ge=1, le=300)
    DB_POOL_RECYCLE: int = Field(default=1800, ge=60, le=86400)

    JWT_SECRET_KEY: str = Field(
        default="change-me-generate-a-random-64-char-hex-secret",
        repr=False,
    )
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = Field(default=480, ge=5)
    ROOT_ADMIN_USERNAME: str = Field(default="admin", min_length=1, max_length=50)

    CORS_ORIGINS: list[str] = Field(
        default_factory=lambda: ["http://localhost:5173", "http://127.0.0.1:5173"]
    )
    UPLOAD_DIR: str = "uploads"
    PUBLIC_TRACE_BASE_URL: str = "http://localhost:5173/trace"

    LLM_PROVIDER: Literal["gemini", "openai"] = "gemini"
    GEMINI_MODEL: str = "gemini-3.5-flash-lite"
    OPENAI_MODEL: str = "gpt-4o-mini"
    LLM_MODEL: str = ""
    LLM_TIMEOUT_SECONDS: float = Field(default=5.0, gt=0.0, le=5.0)
    LLM_DEV_GATEWAY_TIMEOUT_SECONDS: float | None = Field(default=None, gt=0.0, le=30.0)
    LLM_MAX_OUTPUT_TOKENS: int = Field(default=260, ge=64, le=1024)
    LLM_TEMPERATURE: float = Field(default=0.2, ge=0.0, le=1.0)
    GEMINI_API_BASE_URL: str = "https://generativelanguage.googleapis.com"
    OPENAI_API_BASE_URL: str | None = None
    OPENAI_DISABLE_THINKING: bool = True
    OPENAI_API_KEY: str = Field(default="", repr=False)
    GEMINI_API_KEY: str = Field(default="", repr=False)

    @field_validator("ROOT_ADMIN_USERNAME", mode="before")
    @classmethod
    def normalize_root_admin_username(cls, value: str | None) -> str:
        cleaned = str(value or "admin").strip()
        return cleaned or "admin"

    @field_validator("LLM_DEV_GATEWAY_TIMEOUT_SECONDS", mode="before")
    @classmethod
    def normalize_dev_gateway_timeout(cls, value: str | float | None) -> float | None:
        if value is None:
            return None
        if isinstance(value, str) and not value.strip():
            return None
        return float(value)

    @field_validator("OPENAI_API_BASE_URL", mode="before")
    @classmethod
    def normalize_openai_base_url(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = str(value).strip()
        return cleaned or None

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

    def resolve_llm_model(self, provider: Literal["gemini", "openai"] | None = None) -> str:
        """Chọn model khớp provider (tránh truyền model OpenAI sang Gemini và ngược lại)."""
        target = provider or self.LLM_PROVIDER
        override = (self.LLM_MODEL or "").strip()
        if target == "gemini":
            if override.startswith("gemini-"):
                return override
            return (self.GEMINI_MODEL or "gemini-3.5-flash-lite").strip()
        if override and not override.startswith("gemini-"):
            return override
        return (self.OPENAI_MODEL or "gpt-4o-mini").strip()

    def resolve_llm_api_key(self, provider: Literal["gemini", "openai"] | None = None) -> str:
        """Lấy API Key tương ứng với provider từ .env (chỉ phía Backend)."""
        target = provider or self.LLM_PROVIDER
        raw_key = self.GEMINI_API_KEY if target == "gemini" else self.OPENAI_API_KEY
        return (raw_key or "").strip()

    @property
    def active_llm_model(self) -> str:
        return self.resolve_llm_model(self.LLM_PROVIDER)

    @property
    def active_llm_api_key(self) -> str:
        return self.resolve_llm_api_key(self.LLM_PROVIDER)

    @property
    def effective_llm_timeout_seconds(self) -> float:
        """Timeout hiệu lực: luôn <= 5.0s ở production; cho phép nới khi dev/demo gateway."""
        if (
            self.APP_ENV != "production"
            and self.LLM_DEV_GATEWAY_TIMEOUT_SECONDS is not None
        ):
            return float(self.LLM_DEV_GATEWAY_TIMEOUT_SECONDS)
        return float(self.LLM_TIMEOUT_SECONDS)


@lru_cache
def get_settings() -> Settings:
    """Trả về singleton Settings để dùng chung toàn ứng dụng."""
    return Settings()


settings = get_settings()
