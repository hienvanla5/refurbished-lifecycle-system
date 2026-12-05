from typing import Annotated

from fastapi import APIRouter, Depends, Query
from fastapi import status as http_status
from sqlalchemy.orm import Session

from app.api.deps import require_roles
from app.db.session import get_db
from app.models import DeviceType, User, UserRole
from app.schemas import ApiResponse, DeviceModelListPayload, success_response
from app.services import DeviceService

router = APIRouter(prefix="/device-models", tags=["Device Catalog"])


@router.get(
    "",
    response_model=ApiResponse[DeviceModelListPayload],
    status_code=http_status.HTTP_200_OK,
    summary="Danh mục dòng máy hỗ trợ tiếp nhận BM-01",
    description=(
        "Trả về danh sách các dòng máy (Smartphone / Tablet hỗ trợ SIM) đã khai báo "
        "trong bảng `device_models` kèm dung lượng và `base_market_price` phục vụ "
        "lựa chọn model trên biểu mẫu tiếp nhận BM-01."
    ),
)
def list_device_models(
    current_user: Annotated[
        User,
        Depends(require_roles(UserRole.ADMIN, UserRole.SALESPERSON, UserRole.TECHNICIAN)),
    ],
    db: Annotated[Session, Depends(get_db)],
    device_type: Annotated[
        DeviceType | None,
        Query(description="Tùy chọn lọc theo loại thiết bị (SMARTPHONE hoặc TABLET_SIM)"),
    ] = None,
    search: Annotated[
        str | None,
        Query(
            max_length=100,
            description="Tìm theo tên hãng, tên dòng máy hoặc dung lượng lưu trữ",
        ),
    ] = None,
) -> ApiResponse[DeviceModelListPayload]:
    """Endpoint đọc danh mục dòng máy dành cho mọi vai trò đã xác thực."""
    _ = current_user
    models_payload = DeviceService.list_device_models(
        db,
        device_type=device_type,
        search=search,
    )
    return success_response(
        data=models_payload,
        message="Lấy danh mục dòng máy thành công",
        code=http_status.HTTP_200_OK,
    )
