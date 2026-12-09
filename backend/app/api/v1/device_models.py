from typing import Annotated

from fastapi import APIRouter, Depends, Path, Query
from fastapi import status as http_status
from sqlalchemy.orm import Session

from app.api.deps import require_roles
from app.db.session import get_db
from app.models import DeviceType, User, UserRole
from app.schemas import (
    ApiResponse,
    DeviceModelCreateRequest,
    DeviceModelListPayload,
    DeviceModelSummaryPayload,
    DeviceModelUpdateRequest,
    success_response,
)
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
        "lựa chọn model trên biểu mẫu tiếp nhận BM-01 và quản trị danh mục."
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


@router.post(
    "",
    response_model=ApiResponse[DeviceModelSummaryPayload],
    status_code=http_status.HTTP_201_CREATED,
    summary="Thêm mới dòng máy & giá tham chiếu thị trường (ADMIN)",
    description=(
        "Chỉ `ADMIN` được thêm dòng máy mới vào bảng `device_models` kèm giá tham chiếu "
        "`base_market_price >= 0` (chặn trùng tổ hợp hãng + tên dòng máy + dung lượng HTTP 409) "
        "và ghi nhật ký đối soát `DEVICE_MODEL_CREATE`."
    ),
)
def create_device_model(
    payload: DeviceModelCreateRequest,
    current_user: Annotated[User, Depends(require_roles(UserRole.ADMIN))],
    db: Annotated[Session, Depends(get_db)],
) -> ApiResponse[DeviceModelSummaryPayload]:
    """Endpoint thêm mới dòng máy chỉ dành cho ADMIN."""
    created = DeviceService.create_device_model(db, payload, actor=current_user)
    return success_response(
        data=created,
        message="Thêm mới dòng máy thành công",
        code=http_status.HTTP_201_CREATED,
    )


@router.patch(
    "/{model_id}",
    response_model=ApiResponse[DeviceModelSummaryPayload],
    status_code=http_status.HTTP_200_OK,
    summary="Cập nhật dòng máy & giá tham chiếu thị trường (ADMIN)",
    description=(
        "Chỉ `ADMIN` được chỉnh sửa thông tin dòng máy hoặc `base_market_price` (`>= 0`). "
        "Giá tham chiếu mới tự động áp dụng cho các phiếu kiểm định tiếp theo, không sửa "
        "ngược các phiếu đã lập trước đó, và ghi nhật ký `DEVICE_MODEL_UPDATE`."
    ),
)
def update_device_model(
    model_id: Annotated[str, Path(min_length=1, max_length=36, description="Mã dòng máy")],
    payload: DeviceModelUpdateRequest,
    current_user: Annotated[User, Depends(require_roles(UserRole.ADMIN))],
    db: Annotated[Session, Depends(get_db)],
) -> ApiResponse[DeviceModelSummaryPayload]:
    """Endpoint cập nhật dòng máy chỉ dành cho ADMIN."""
    updated = DeviceService.update_device_model(db, model_id, payload, actor=current_user)
    return success_response(
        data=updated,
        message="Cập nhật dòng máy thành công",
        code=http_status.HTTP_200_OK,
    )
