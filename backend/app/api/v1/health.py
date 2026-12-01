from typing import Annotated

from fastapi import APIRouter, Query

from app.core.config import settings
from app.core.exceptions import ServiceUnavailableError
from app.db.session import check_db_connection
from app.schemas.common import ApiResponse, HealthPayload, success_response

router = APIRouter(tags=["System"])


def build_health_payload(database_status: str = "not_checked") -> HealthPayload:
    """Dựng payload trạng thái ứng dụng dùng chung giữa / và /api/v1/health."""
    return HealthPayload(
        status="ok",
        app_name=settings.APP_NAME,
        environment=settings.APP_ENV,
        version=settings.APP_VERSION,
        database=database_status,
    )


@router.get(
    "/health",
    response_model=ApiResponse[HealthPayload],
    summary="Kiểm tra trạng thái Backend API và kết nối PostgreSQL",
)
def read_health(
    check_db: Annotated[
        bool,
        Query(description="Nếu true, thực hiện truy vấn SELECT 1 kiểm tra PostgreSQL"),
    ] = False,
) -> ApiResponse[HealthPayload]:
    """Trả về trạng thái hoạt động chuẩn JSON Envelope 4 trường."""
    if not check_db:
        return success_response(
            data=build_health_payload(),
            message="Backend API đang hoạt động",
        )

    if not check_db_connection():
        raise ServiceUnavailableError("Không thể kết nối tới cơ sở dữ liệu PostgreSQL")

    return success_response(
        data=build_health_payload(database_status="connected"),
        message="Backend API và PostgreSQL đang hoạt động",
    )
