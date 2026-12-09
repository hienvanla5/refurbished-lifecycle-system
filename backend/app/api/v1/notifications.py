from typing import Annotated

from fastapi import APIRouter, Depends, Query
from fastapi import status as http_status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.db.session import get_db
from app.models import User
from app.schemas import (
    ApiResponse,
    NotificationListPayload,
    NotificationReadRequest,
    NotificationReadResultPayload,
    NotificationType,
    success_response,
)
from app.services import NotificationService

router = APIRouter(prefix="/notifications", tags=["Notifications"])


@router.get(
    "",
    response_model=ApiResponse[NotificationListPayload],
    status_code=http_status.HTTP_200_OK,
    summary="Lấy danh sách thông báo nội bộ In-app (Tất cả vai trò đăng nhập)",
    description=(
        "Tổng hợp thời gian thực trên 14 bảng chuẩn 3NF (không chứa PII khách hàng): "
        "cảnh báo máy không đạt chuẩn `REJECTED` (UC02-E2) cho `ADMIN`/`SALESPERSON`, "
        "phiếu bảo hành mới `RECEIVED` (UC05) theo vai trò, và cảnh báo tồn kho linh kiện "
        "dưới ngưỡng cho `ADMIN`."
    ),
)
def list_notifications(
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
    unread_only: Annotated[
        bool,
        Query(description="Chỉ lấy các thông báo chưa đọc của người dùng hiện hành"),
    ] = False,
    notification_type: Annotated[
        NotificationType | None,
        Query(
            description=(
                "Lọc theo nhóm sự kiện: INSPECTION_REJECTED, WARRANTY_NEW, PART_LOW_STOCK"
            )
        ),
    ] = None,
    limit: Annotated[
        int,
        Query(ge=1, le=50, description="Số thông báo tối đa trả về (1..50)"),
    ] = 20,
) -> ApiResponse[NotificationListPayload]:
    """Endpoint lấy thông báo nội bộ cho Chuông thông báo trên Header Web & Android."""
    payload = NotificationService.list_notifications(
        db,
        actor=current_user,
        unread_only=unread_only,
        notification_type=notification_type,
        limit=limit,
    )
    return success_response(
        data=payload,
        message="Lấy danh sách thông báo thành công",
        code=http_status.HTTP_200_OK,
    )


@router.patch(
    "",
    response_model=ApiResponse[NotificationReadResultPayload],
    status_code=http_status.HTTP_200_OK,
    summary="Đánh dấu đã đọc một hoặc toàn bộ thông báo (Tất cả vai trò đăng nhập)",
    description=(
        "Ghi nhận trạng thái đã đọc theo từng tài khoản vào `audit_logs` "
        "(`NOTIFICATION_READ` hoặc `NOTIFICATION_READ_ALL`), hỗ trợ gọi lặp lại idempotent."
    ),
)
def mark_notifications_read(
    payload: NotificationReadRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> ApiResponse[NotificationReadResultPayload]:
    """Endpoint đánh dấu đã đọc thông báo cho người dùng hiện hành."""
    result = NotificationService.mark_notifications_read(
        db,
        actor=current_user,
        payload=payload,
    )
    msg = (
        "Đã đánh dấu đọc toàn bộ thông báo"
        if result.mark_all
        else "Đã đánh dấu đọc thông báo"
    )
    return success_response(
        data=result,
        message=msg,
        code=http_status.HTTP_200_OK,
    )
