from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from app.api.v1.health import build_health_payload
from app.api.v1.router import STANDARD_ERROR_RESPONSES, api_router
from app.core.config import Settings, settings
from app.core.exceptions import register_exception_handlers
from app.core.logging import setup_logging
from app.schemas.common import ApiResponse, HealthPayload, success_response
from app.services.llm_client import clear_shared_llm_clients


@asynccontextmanager
async def _app_lifespan(_app: FastAPI) -> AsyncIterator[None]:
    try:
        yield
    finally:
        clear_shared_llm_clients()


def create_app(app_settings: Settings | None = None) -> FastAPI:
    """Khởi tạo ứng dụng FastAPI kèm cấu hình, CORS, Global Exception Handler và v1 Router."""
    active_settings = app_settings or settings
    active_settings.validate_production_safety()
    setup_logging(debug=active_settings.DEBUG)

    docs_enabled = active_settings.api_docs_enabled
    application = FastAPI(
        title=active_settings.APP_NAME,
        description="API Hệ thống quản lý kiểm định và truy xuất vòng đời thiết bị điện tử cũ",
        version=active_settings.APP_VERSION,
        docs_url="/docs" if docs_enabled else None,
        redoc_url="/redoc" if docs_enabled else None,
        openapi_url="/openapi.json" if docs_enabled else None,
        responses=STANDARD_ERROR_RESPONSES,
        lifespan=_app_lifespan,
    )

    application.add_middleware(
        CORSMiddleware,
        allow_origins=active_settings.CORS_ORIGINS,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    register_exception_handlers(application)
    application.include_router(api_router, prefix=active_settings.API_V1_PREFIX)

    active_settings.upload_path.mkdir(parents=True, exist_ok=True)
    application.mount(
        "/uploads",
        StaticFiles(directory=str(active_settings.upload_path)),
        name="uploads",
    )

    @application.get(
        "/",
        response_model=ApiResponse[HealthPayload],
        tags=["System"],
        summary="Root Health Check",
    )
    def health_check() -> ApiResponse[HealthPayload]:
        return success_response(
            data=build_health_payload(),
            message="Backend API is running",
        )

    return application


app = create_app()
