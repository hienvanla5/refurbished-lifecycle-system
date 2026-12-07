from typing import Annotated

from fastapi import APIRouter, Body, Depends, Query
from fastapi import status as http_status
from sqlalchemy.orm import Session

from app.api.deps import require_roles
from app.db.session import get_db
from app.models import PaymentMethod, User, UserRole
from app.schemas import (
    ApiResponse,
    SalesInvoiceCreateRequest,
    SalesInvoiceListPayload,
    SalesInvoicePayload,
    success_response,
)
from app.services import SalesService

router = APIRouter(prefix="/sales", tags=["Retail Sales & E-Warranty Activation"])

_CREATE_INVOICE_EXAMPLES = {
    "new_buyer_retail_sale": {
        "summary": (
            "1. Lập hóa đơn bán lẻ cho khách mua mới "
            "(tự lấy giá chốt & hạn bảo hành theo hạng)"
        ),
        "description": (
            "Chỉ áp dụng cho thiết bị ở trạng thái `READY_FOR_SALE`. Hệ thống tự gán thời hạn "
            "bảo hành theo phân hạng đã khóa (`A: 12 tháng`, `B: 6 tháng`, `C: 3 tháng`) và "
            "chuyển thiết bị sang `SOLD`."
        ),
        "value": {
            "device_id": "<dán device_id trạng thái READY_FOR_SALE>",
            "payment_method": "BANK_TRANSFER",
            "buyer": {
                "full_name": "Lê Minh Khang",
                "phone_number": "0988777666",
                "cccd_number": "001201008899",
                "address": "45 Cầu Giấy, Hà Nội",
            },
            "note": "Khách kiểm tra máy và quét tem QR tại quầy",
        },
    },
    "custom_sale_price_cash": {
        "summary": "2. Bán tiền mặt với giá thực thu điều chỉnh",
        "value": {
            "device_id": "<dán device_id trạng thái READY_FOR_SALE>",
            "payment_method": "CASH",
            "sale_price": "15500000.00",
            "buyer": {
                "full_name": "Phạm Thu Hà",
                "phone_number": "0977112233",
            },
        },
    },
}


@router.get(
    "/invoices",
    response_model=ApiResponse[SalesInvoiceListPayload],
    status_code=http_status.HTTP_200_OK,
    summary="Danh sách hóa đơn bán lẻ phân trang & tổng doanh thu",
    description=(
        "Tra cứu danh sách hóa đơn bán lẻ đã xuất, hỗ trợ tìm theo mã hóa đơn `INV-...`, "
        "mã phiếu `REC-...`, IMEI hoặc tên người mua (tự động che SĐT/CCCD theo BR-06)."
    ),
)
def list_sales_invoices(
    current_user: Annotated[
        User,
        Depends(require_roles(UserRole.SALESPERSON, UserRole.ADMIN)),
    ],
    db: Annotated[Session, Depends(get_db)],
    search: Annotated[
        str | None,
        Query(
            max_length=100,
            description="Tìm theo mã hóa đơn, mã phiếu tiếp nhận, IMEI hoặc tên người mua",
        ),
    ] = None,
    payment_method: Annotated[
        PaymentMethod | None,
        Query(description="Lọc theo phương thức thanh toán (CASH, BANK_TRANSFER, CARD)"),
    ] = None,
    page: Annotated[int, Query(ge=1, description="Số trang cần lấy (từ 1)")] = 1,
    page_size: Annotated[int, Query(ge=1, le=100, description="Số hóa đơn mỗi trang")] = 20,
) -> ApiResponse[SalesInvoiceListPayload]:
    """Endpoint danh sách hóa đơn bán lẻ dành cho SALESPERSON và ADMIN."""
    _ = current_user
    list_payload = SalesService.list_invoices(
        db,
        search=search,
        payment_method=payment_method,
        page=page,
        page_size=page_size,
    )
    return success_response(
        data=list_payload,
        message="Lấy danh sách hóa đơn bán lẻ thành công",
        code=http_status.HTTP_200_OK,
    )


@router.get(
    "/invoices/{invoice_id}",
    response_model=ApiResponse[SalesInvoicePayload],
    status_code=http_status.HTTP_200_OK,
    summary="Chi tiết hóa đơn bán lẻ & hạn bảo hành điện tử",
)
def get_sales_invoice_detail(
    invoice_id: str,
    current_user: Annotated[
        User,
        Depends(require_roles(UserRole.SALESPERSON, UserRole.ADMIN)),
    ],
    db: Annotated[Session, Depends(get_db)],
) -> ApiResponse[SalesInvoicePayload]:
    """Endpoint chi tiết hóa đơn bán lẻ dành cho SALESPERSON và ADMIN."""
    _ = current_user
    invoice_payload = SalesService.get_invoice_detail(db, invoice_id=invoice_id)
    return success_response(
        data=invoice_payload,
        message="Lấy chi tiết hóa đơn bán lẻ thành công",
        code=http_status.HTTP_200_OK,
    )


@router.post(
    "/invoices",
    response_model=ApiResponse[SalesInvoicePayload],
    status_code=http_status.HTTP_201_CREATED,
    summary="Lập hóa đơn bán lẻ (READY_FOR_SALE -> SOLD) & kích hoạt bảo hành theo hạng (TR-07)",
    description=(
        "Khóa hàng nguyên tử bằng `SELECT ... FOR UPDATE`, kiểm tra thiết bị ở trạng thái "
        "`READY_FOR_SALE`, lưu hồ sơ người mua, tự động gán thời hạn bảo hành điện tử theo hạng "
        "(`A = 12 tháng`, `B = 6 tháng`, `C = 3 tháng`), chuyển thiết bị sang `SOLD` và ghi "
        "`AuditLog(SALE_INVOICE_CREATE)`. Trả HTTP 409 nếu máy chưa ở trạng thái `READY_FOR_SALE`."
    ),
)
def create_sales_invoice(
    payload: Annotated[
        SalesInvoiceCreateRequest,
        Body(openapi_examples=_CREATE_INVOICE_EXAMPLES),
    ],
    current_user: Annotated[
        User,
        Depends(require_roles(UserRole.SALESPERSON, UserRole.ADMIN)),
    ],
    db: Annotated[Session, Depends(get_db)],
) -> ApiResponse[SalesInvoicePayload]:
    """Endpoint lập hóa đơn bán lẻ dành cho SALESPERSON và ADMIN."""
    invoice_payload = SalesService.create_invoice(
        db,
        payload=payload,
        actor=current_user,
    )
    return success_response(
        data=invoice_payload,
        message=(
            f"Xuất hóa đơn {invoice_payload.invoice_code} và kích hoạt bảo hành "
            f"{invoice_payload.warranty_months} tháng thành công"
        ),
        code=http_status.HTTP_201_CREATED,
    )
