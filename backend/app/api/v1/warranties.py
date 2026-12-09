from typing import Annotated

from fastapi import APIRouter, Body, Depends, Query
from fastapi import status as http_status
from sqlalchemy.orm import Session

from app.api.deps import require_roles
from app.core.exceptions import BadRequestError
from app.db.session import get_db
from app.models import User, UserRole, WarrantyTicketStatus
from app.schemas import (
    ApiResponse,
    WarrantyLookupPayload,
    WarrantyTechnicianListPayload,
    WarrantyTicketCreateRequest,
    WarrantyTicketItemPayload,
    WarrantyTicketListPayload,
    WarrantyTicketStatusUpdateRequest,
    success_response,
)
from app.services import WarrantyService

router = APIRouter(prefix="/warranties", tags=["Electronic Warranty Management"])

_CREATE_TICKET_EXAMPLES = {
    "open_warranty_assigned": {
        "summary": "1. Tiếp nhận bảo hành và phân công ngay kỹ thuật viên",
        "value": {
            "device_id": "<dán device_id trạng thái SOLD còn hạn bảo hành>",
            "issue_description": "Loa ngoài bị rè khi nghe gọi, ngoại quan nguyên vẹn không rơi vỡ",
            "technician_id": "<tùy chọn user_id kỹ thuật viên từ GET /warranties/technicians>",
        },
    },
    "open_warranty_unassigned": {
        "summary": "2. Tiếp nhận vào hàng chờ (kỹ thuật viên tự nhận khi chẩn đoán)",
        "value": {
            "device_id": "<dán device_id trạng thái SOLD còn hạn bảo hành>",
            "issue_description": "Cổng sạc tiếp xúc chập chờn khi cắm cáp chính hãng",
        },
    },
}

_UPDATE_STATUS_EXAMPLES = {
    "start_diagnosing": {
        "summary": "1. Kỹ thuật viên nhận kiểm tra lỗi (RECEIVED -> DIAGNOSING)",
        "value": {
            "ticket_status": "DIAGNOSING",
            "resolution_note": "Đã tiếp nhận máy tại bàn kỹ thuật, đang đo dòng nguồn và loa",
        },
    },
    "start_repairing": {
        "summary": "2. Chuyển sang sửa chữa (DIAGNOSING -> REPAIRING)",
        "value": {
            "ticket_status": "REPAIRING",
            "resolution_note": "Xác định màng loa lỗi phần cứng, tiến hành thay loa bảo hành",
        },
    },
    "complete_and_return": {
        "summary": "3. Hoàn tất trả máy về SOLD (REPAIRING -> COMPLETED)",
        "value": {
            "ticket_status": "COMPLETED",
            "resolution_note": "Đã thay cụm loa ngoài miễn phí và kiểm tra âm thanh đạt chuẩn",
        },
    },
    "reject_user_damage": {
        "summary": "4. Từ chối bảo hành do lỗi người dùng (trả máy về SOLD)",
        "value": {
            "ticket_status": "REJECTED",
            "resolution_note": (
                "Phát hiện máy vào nước, giấy quỳ đổi đỏ và bo mạch oxy hóa; "
                "không thuộc phạm vi bảo hành miễn phí"
            ),
        },
    },
}


@router.get(
    "/technicians",
    response_model=ApiResponse[WarrantyTechnicianListPayload],
    status_code=http_status.HTTP_200_OK,
    summary="Danh sách kỹ thuật viên đang hoạt động để phân công bảo hành",
)
def list_warranty_technicians(
    current_user: Annotated[
        User,
        Depends(require_roles(UserRole.ADMIN, UserRole.SALESPERSON, UserRole.TECHNICIAN)),
    ],
    db: Annotated[Session, Depends(get_db)],
) -> ApiResponse[WarrantyTechnicianListPayload]:
    """Endpoint lấy danh sách kỹ thuật viên kèm số phiếu bảo hành đang mở."""
    _ = current_user
    payload = WarrantyService.list_technicians(db)
    return success_response(
        data=payload,
        message="Lấy danh sách kỹ thuật viên thành công",
        code=http_status.HTTP_200_OK,
    )


@router.get(
    "/lookup",
    response_model=ApiResponse[WarrantyLookupPayload],
    status_code=http_status.HTTP_200_OK,
    summary="Tra cứu thông tin hóa đơn & hạn bảo hành điện tử theo IMEI / QR (FR-11)",
    description=(
        "Tra cứu thiết bị và thời hạn bảo hành điện tử bằng IMEI 15 số, mã QR 64 ký tự "
        "(hoặc URL `/trace/...`), mã hóa đơn `INV-...` hay mã phiếu `REC-...`. Trả rõ "
        "còn/hết hạn, số ngày còn lại hoặc quá hạn, phiếu đang mở và danh sách kỹ thuật viên."
    ),
)
def lookup_warranty(
    current_user: Annotated[
        User,
        Depends(require_roles(UserRole.ADMIN, UserRole.SALESPERSON, UserRole.TECHNICIAN)),
    ],
    db: Annotated[Session, Depends(get_db)],
    query: Annotated[
        str | None,
        Query(
            max_length=256,
            description=(
                "IMEI 15 số, mã QR (hoặc URL /trace/...), mã hóa đơn INV-... hoặc mã REC-..."
            ),
        ),
    ] = None,
    imei: Annotated[
        str | None,
        Query(max_length=32, description="Bí danh tùy chọn: tra cứu nhanh theo IMEI"),
    ] = None,
    qr_code: Annotated[
        str | None,
        Query(max_length=256, description="Bí danh tùy chọn: tra cứu nhanh theo token/URL QR"),
    ] = None,
) -> ApiResponse[WarrantyLookupPayload]:
    """Endpoint tra cứu hạn bảo hành điện tử dành cho mọi vai trò đã xác thực."""
    _ = current_user
    effective_query = query or imei or qr_code
    if not effective_query or not effective_query.strip():
        raise BadRequestError(
            "Vui lòng truyền tham số `query` (IMEI, mã QR, mã hóa đơn hoặc mã phiếu)",
            errors=[
                {
                    "field": "query",
                    "message": "Thiếu từ khóa tra cứu bảo hành",
                    "type": "missing_warranty_query",
                }
            ],
        )
    lookup_payload = WarrantyService.lookup_warranty(db, raw_query=effective_query)
    return success_response(
        data=lookup_payload,
        message="Tra cứu thông tin bảo hành điện tử thành công",
        code=http_status.HTTP_200_OK,
    )


@router.get(
    "/tickets",
    response_model=ApiResponse[WarrantyTicketListPayload],
    status_code=http_status.HTTP_200_OK,
    summary="Danh sách phiếu bảo hành phân trang, đếm trạng thái & lọc theo kỹ thuật viên",
)
def list_warranty_tickets(
    current_user: Annotated[
        User,
        Depends(require_roles(UserRole.ADMIN, UserRole.SALESPERSON, UserRole.TECHNICIAN)),
    ],
    db: Annotated[Session, Depends(get_db)],
    ticket_status: Annotated[
        WarrantyTicketStatus | None,
        Query(
            description=(
                "Lọc theo trạng thái phiếu (RECEIVED/DIAGNOSING/REPAIRING/COMPLETED/REJECTED)"
            )
        ),
    ] = None,
    open_only: Annotated[
        bool,
        Query(description="Đặt true để chỉ lấy phiếu đang mở (chưa COMPLETED/REJECTED)"),
    ] = False,
    technician_id: Annotated[
        str | None,
        Query(max_length=36, description="Lọc theo kỹ thuật viên được phân công"),
    ] = None,
    unassigned_only: Annotated[
        bool,
        Query(description="Đặt true để chỉ lấy phiếu chưa gán kỹ thuật viên"),
    ] = False,
    mine_or_unassigned: Annotated[
        bool,
        Query(
            description=(
                "Đặt true để lấy các phiếu được giao cho tài khoản hiện tại hoặc chưa có ai nhận"
            )
        ),
    ] = False,
    device_id: Annotated[
        str | None,
        Query(max_length=36, description="Lọc theo mã thiết bị cụ thể"),
    ] = None,
    search: Annotated[
        str | None,
        Query(
            max_length=100,
            description=(
                "Tìm theo mã phiếu WAR-..., hóa đơn INV-..., IMEI, tên khách hoặc mô tả lỗi"
            ),
        ),
    ] = None,
    page: Annotated[int, Query(ge=1, description="Số trang cần lấy (từ 1)")] = 1,
    page_size: Annotated[int, Query(ge=1, le=100, description="Số phiếu trên mỗi trang")] = 20,
) -> ApiResponse[WarrantyTicketListPayload]:
    """Endpoint danh sách phiếu bảo hành dành cho ADMIN, SALESPERSON và TECHNICIAN."""
    list_payload = WarrantyService.list_tickets(
        db,
        actor=current_user,
        ticket_status=ticket_status,
        open_only=open_only,
        technician_id=technician_id,
        unassigned_only=unassigned_only,
        mine_or_unassigned=mine_or_unassigned,
        device_id=device_id,
        search=search,
        page=page,
        page_size=page_size,
    )
    return success_response(
        data=list_payload,
        message="Lấy danh sách phiếu bảo hành thành công",
        code=http_status.HTTP_200_OK,
    )


@router.post(
    "/tickets",
    response_model=ApiResponse[WarrantyTicketItemPayload],
    status_code=http_status.HTTP_201_CREATED,
    summary="Tạo phiếu tiếp nhận bảo hành (SOLD -> IN_WARRANTY) & chặn mở trùng (TR-08)",
    description=(
        "Khóa hàng nguyên tử `SELECT ... FOR UPDATE`, kiểm tra thiết bị ở trạng thái `SOLD` và "
        "còn trong thời hạn bảo hành điện tử, chặn mở trùng phiếu đang xử lý qua service và "
        "Partial Unique Index `idx_warranty_open_unique` (HTTP 409), tùy chọn gán `technician_id` "
        "và chuyển thiết bị sang `IN_WARRANTY`."
    ),
)
def create_warranty_ticket(
    payload: Annotated[
        WarrantyTicketCreateRequest,
        Body(openapi_examples=_CREATE_TICKET_EXAMPLES),
    ],
    current_user: Annotated[
        User,
        Depends(require_roles(UserRole.SALESPERSON, UserRole.ADMIN)),
    ],
    db: Annotated[Session, Depends(get_db)],
) -> ApiResponse[WarrantyTicketItemPayload]:
    """Endpoint lập phiếu bảo hành điện tử dành cho SALESPERSON và ADMIN."""
    ticket_payload = WarrantyService.create_ticket(
        db,
        payload=payload,
        actor=current_user,
    )
    return success_response(
        data=ticket_payload,
        message=f"Đã lập phiếu bảo hành {ticket_payload.ticket_code} thành công",
        code=http_status.HTTP_201_CREATED,
    )


@router.patch(
    "/tickets/{ticket_id}/status",
    response_model=ApiResponse[WarrantyTicketItemPayload],
    status_code=http_status.HTTP_200_OK,
    summary="Cập nhật tiến độ xử lý & đóng phiếu bảo hành trả máy về SOLD (BE-029)",
    description=(
        "Chuyển trạng thái tuần tự `RECEIVED -> DIAGNOSING -> REPAIRING -> COMPLETED/REJECTED` "
        "(hoặc đóng `REJECTED` ngay từ `RECEIVED`/`DIAGNOSING` nếu phát hiện lỗi người dùng). "
        "Nếu phiếu chưa có kỹ thuật viên và Kỹ thuật viên cập nhật sang `DIAGNOSING`, hệ thống "
        "tự gán `technician_id`. Chặn chuyển sang `REPAIRING` với HTTP 409 nếu phiếu vẫn chưa "
        "có kỹ thuật viên phụ trách (`technician_id IS NULL`). Khi đóng `COMPLETED`/`REJECTED`, "
        "bắt buộc ghi `resolution_note`, đặt `closed_at` và tự động trả thiết bị từ `IN_WARRANTY` "
        "về `SOLD`."
    ),
)
def update_warranty_ticket_status(
    ticket_id: str,
    payload: Annotated[
        WarrantyTicketStatusUpdateRequest,
        Body(openapi_examples=_UPDATE_STATUS_EXAMPLES),
    ],
    current_user: Annotated[
        User,
        Depends(require_roles(UserRole.TECHNICIAN, UserRole.SALESPERSON, UserRole.ADMIN)),
    ],
    db: Annotated[Session, Depends(get_db)],
) -> ApiResponse[WarrantyTicketItemPayload]:
    """Endpoint cập nhật tiến độ & đóng phiếu bảo hành cho TECHNICIAN, SALESPERSON và ADMIN."""
    updated = WarrantyService.update_ticket_status(
        db,
        ticket_id=ticket_id,
        payload=payload,
        actor=current_user,
    )
    if updated.ticket_status == WarrantyTicketStatus.COMPLETED:
        msg = f"Đã hoàn tất phiếu bảo hành {updated.ticket_code} và trả máy về trạng thái đã bán"
    elif updated.ticket_status == WarrantyTicketStatus.REJECTED:
        msg = f"Đã đóng phiếu {updated.ticket_code} (từ chối bảo hành) và trả máy cho khách"
    else:
        msg = f"Đã cập nhật tiến độ phiếu bảo hành {updated.ticket_code} thành công"
    return success_response(
        data=updated,
        message=msg,
        code=http_status.HTTP_200_OK,
    )
