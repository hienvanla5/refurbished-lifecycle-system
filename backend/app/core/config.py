import json
from functools import lru_cache
from pathlib import Path
from typing import Literal, Self
from urllib.parse import urlparse

from pydantic import Field, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parents[2]
ENV_FILE = BACKEND_DIR / ".env"

DEFAULT_JWT_SECRET_KEY = "change-me-generate-a-random-64-char-hex-secret"
MIN_PRODUCTION_JWT_SECRET_LENGTH = 32
_LOCALHOST_HOSTNAMES: frozenset[str] = frozenset(
    {"localhost", "127.0.0.1", "0.0.0.0", "::1"}
)
_WEAK_SECRET_MARKERS: tuple[str, ...] = (
    "change-me",
    "changeme",
    "replace-me",
    "your-secret",
    "example-secret",
)


def _url_targets_localhost(raw_value: str) -> bool:
    """Kiểm tra URL/Origin có trỏ về localhost hoặc loopback nội bộ hay không."""
    cleaned = raw_value.strip()
    if not cleaned:
        return False
    probe = cleaned if "://" in cleaned else f"http://{cleaned}"
    hostname = (urlparse(probe).hostname or "").strip().lower()
    if hostname in _LOCALHOST_HOSTNAMES or hostname.endswith(".localhost"):
        return True
    return False


def _is_weak_jwt_secret(secret: str) -> bool:
    """Kiểm tra JWT_SECRET_KEY còn là giá trị mẫu, rỗng hoặc quá ngắn (< 32 ký tự)."""
    cleaned = secret.strip()
    if len(cleaned) < MIN_PRODUCTION_JWT_SECRET_LENGTH:
        return True
    if cleaned == DEFAULT_JWT_SECRET_KEY:
        return True
    lowered = cleaned.lower()
    return any(marker in lowered for marker in _WEAK_SECRET_MARKERS)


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
    ENABLE_API_DOCS: bool | None = None
    ALLOW_LOCALHOST_PROD: bool = False
    API_V1_PREFIX: str = "/api/v1"

    DATABASE_URL: str = (
        "postgresql+psycopg2://admin:adminpassword@localhost:5432/device_lifecycle_db"
    )
    DB_POOL_SIZE: int = Field(default=20, ge=1, le=100)
    DB_MAX_OVERFLOW: int = Field(default=20, ge=0, le=100)
    DB_POOL_TIMEOUT: int = Field(default=30, ge=1, le=300)
    DB_POOL_RECYCLE: int = Field(default=1800, ge=60, le=86400)

    JWT_SECRET_KEY: str = Field(
        default=DEFAULT_JWT_SECRET_KEY,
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

    @field_validator("ENABLE_API_DOCS", mode="before")
    @classmethod
    def normalize_enable_api_docs(cls, value: str | bool | None) -> str | bool | None:
        if value is None:
            return None
        if isinstance(value, str) and not value.strip():
            return None
        return value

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

    @model_validator(mode="after")
    def validate_production_safety(self) -> Self:
        """Fail-fast khi APP_ENV=production dùng secret yếu hoặc trỏ localhost (IMP-05)."""
        if self.APP_ENV != "production":
            return self

        if _is_weak_jwt_secret(self.JWT_SECRET_KEY):
            raise ValueError(
                "Cấu hình APP_ENV=production không hợp lệ: JWT_SECRET_KEY phải là chuỗi "
                f"ngẫu nhiên dài tối thiểu {MIN_PRODUCTION_JWT_SECRET_LENGTH} ký tự và "
                "không được dùng giá trị mẫu mặc định."
            )

        if not self.ALLOW_LOCALHOST_PROD:
            trace_url = (self.PUBLIC_TRACE_BASE_URL or "").strip()
            if not trace_url or _url_targets_localhost(trace_url):
                raise ValueError(
                    "Cấu hình APP_ENV=production không hợp lệ: PUBLIC_TRACE_BASE_URL không "
                    "được rỗng hoặc trỏ về localhost/127.0.0.1 (đặt ALLOW_LOCALHOST_PROD=true "
                    "nếu chạy chế độ demo tự ký cục bộ)."
                )

            if not self.CORS_ORIGINS:
                raise ValueError(
                    "Cấu hình APP_ENV=production không hợp lệ: CORS_ORIGINS không được rỗng."
                )

            for origin in self.CORS_ORIGINS:
                cleaned_origin = origin.strip()
                if cleaned_origin == "*" or _url_targets_localhost(cleaned_origin):
                    raise ValueError(
                        "Cấu hình APP_ENV=production không hợp lệ: CORS_ORIGINS không được "
                        f"chứa '{cleaned_origin}' (đặt ALLOW_LOCALHOST_PROD=true nếu chạy "
                        "chế độ demo cục bộ)."
                    )

        return self

    @property
    def api_docs_enabled(self) -> bool:
        """Bật/tắt Swagger/ReDoc/OpenAPI: mặc định tắt ở production, bật ở dev (IMP-06)."""
        if self.ENABLE_API_DOCS is not None:
            return bool(self.ENABLE_API_DOCS)
        return self.APP_ENV != "production"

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
