from typing import Annotated

from fastapi import APIRouter, Body, Depends, status
from sqlalchemy.orm import Session

from app.api.deps import require_roles
from app.db.session import get_db
from app.models import User, UserRole
from app.schemas import (
    ApiResponse,
    DeviceReceivePayload,
    DeviceReceiveRequest,
    success_response,
)
from app.services import DeviceService

router = APIRouter(prefix="/devices", tags=["Device Intake & Lifecycle (BM-01)"])

_RECEIVE_OPENAPI_EXAMPLES = {
    "new_seller_bm01": {
        "summary": "1. Tiếp nhận máy mới kèm thông tin người bán (BM-01)",
        "description": "Gửi object `seller` mới (KHÔNG gửi `seller_id` đồng thời).",
        "value": {
            "model_id": "mdl-apple-ip14pro-256",
            "imei_1": "353912345678901",
            "imei_2": "353912345678902",
            "serial_number": "F2LX9876Q1MN",
            "color": "Deep Purple",
            "accessories_note": "Thân máy trần, kèm hộp gốc",
            "initial_condition_note": "Trầy nhẹ góc dưới, màn hình không nứt",
            "specs_json": {"ram": "6GB", "battery_design_mah": 3200},
            "seller": {
                "full_name": "Nguyễn Văn An",
                "phone_number": "0909123456",
                "cccd_number": "001099000123",
                "address": "123 Nguyễn Trãi, Thanh Xuân, Hà Nội",
            },
        },
    },
    "usb_scanner_newline": {
        "summary": "2. Mô phỏng đầu đọc mã vạch USB (IMEI kèm \\r\\n)",
        "description": "Backend tự động cắt khoảng trắng/Enter ở cuối IMEI trước khi validate.",
        "value": {
            "model_id": "mdl-samsung-s23u-256",
            "imei_1": "353912345678911\r\n",
            "color": "Phantom Black",
            "seller": {
                "full_name": "Trần Thị Minh",
                "phone_number": "0912345678",
                "cccd_number": "001195000789",
            },
        },
    },
    "existing_seller_id": {
        "summary": "3. Tái sử dụng seller_id khách hàng đã có",
        "description": (
            "Chỉ gửi `seller_id` (lấy `seller_id` từ lần tiếp nhận trước) và bỏ `seller`."
        ),
        "value": {
            "model_id": "mdl-apple-ipadair5-64",
            "imei_1": "353912345678921",
            "color": "Starlight",
            "seller_id": "<dán seller_id vừa tạo ở bước 1>",
        },
    },
}


@router.post(
    "/receive",
    response_model=ApiResponse[DeviceReceivePayload],
    status_code=status.HTTP_201_CREATED,
    summary="Tiếp nhận thiết bị cũ theo mẫu BM-01",
    description=(
        "Tạo hồ sơ tiếp nhận BM-01, kiểm tra định dạng IMEI 15 chữ số và quy tắc "
        "Partial Unique Index BR-01 (chặn IMEI đang xử lý, cho phép thu mua lại máy đã "
        "SOLD hoặc RETURNED_TO_SELLER) và sinh mã phiếu REC-YYYYMMDD-XXXX. "
        "Lưu ý: chỉ truyền `seller` (khách mới) HOẶC `seller_id` (khách có sẵn)."
    ),
)
def receive_device(
    payload: Annotated[
        DeviceReceiveRequest,
        Body(openapi_examples=_RECEIVE_OPENAPI_EXAMPLES),
    ],
    current_user: Annotated[
        User,
        Depends(require_roles(UserRole.SALESPERSON, UserRole.ADMIN)),
    ],
    db: Annotated[Session, Depends(get_db)],
) -> ApiResponse[DeviceReceivePayload]:
    """Endpoint tiếp nhận thiết bị đầu vào dành cho SALESPERSON và ADMIN."""
    device_payload = DeviceService.receive_device(
        session=db,
        payload=payload,
        actor=current_user,
    )
    return success_response(
        data=device_payload,
        message="Tạo phiếu tiếp nhận thiết bị thành công",
        code=status.HTTP_201_CREATED,
    )
