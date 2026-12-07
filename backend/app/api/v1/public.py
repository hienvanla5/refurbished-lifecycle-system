from typing import Annotated

from fastapi import APIRouter, Depends, Path
from fastapi import status as http_status
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.schemas import ApiResponse, PublicTracePayload, success_response
from app.services import QRPassportService

router = APIRouter(prefix="/public", tags=["Public QR Digital Product Passport (DPP)"])


@router.get(
    "/trace/{qr_code}",
    response_model=ApiResponse[PublicTracePayload],
    status_code=http_status.HTTP_200_OK,
    summary="Tra cứu Hộ chiếu Sản phẩm Số (DPP) công khai không cần đăng nhập (BR-06)",
    description=(
        "Endpoint công khai dành cho khách hàng quét mã QR trên thiết bị đã khóa bất biến. "
        "Không yêu cầu JWT, sử dụng Response DTO độc lập tuyệt đối không chứa PII "
        "(`full_name`, `phone_number`, `cccd_number`, `address`, `seller_id`, `buyer_id`) "
        "và trả về HTTP 404 nếu mã QR giả, sai định dạng hoặc thiết bị chưa được khóa."
    ),
)
def get_public_trace_passport(
    qr_code: Annotated[
        str,
        Path(
            min_length=1,
            max_length=128,
            description="Token QR Passport 64 ký tự hex của thiết bị đã khóa",
        ),
    ],
    db: Annotated[Session, Depends(get_db)],
) -> ApiResponse[PublicTracePayload]:
    """Endpoint công khai trả về Hộ chiếu Sản phẩm Số ẩn hoàn toàn PII."""
    passport_payload = QRPassportService.get_public_trace_passport(
        db,
        qr_code=qr_code,
    )
    return success_response(
        data=passport_payload,
        message="Truy xuất Hộ chiếu Sản phẩm Số thành công",
        code=http_status.HTTP_200_OK,
    )
