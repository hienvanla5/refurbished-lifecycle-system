from datetime import date
from typing import Annotated

from fastapi import APIRouter, Depends, Query
from fastapi import status as http_status
from sqlalchemy.orm import Session

from app.api.deps import require_roles
from app.db.session import get_db
from app.models import User, UserRole
from app.schemas import ApiResponse, DashboardStatsPayload, success_response
from app.services import DashboardService

router = APIRouter(prefix="/dashboard", tags=["Dashboard & Analytics (FR-12)"])


@router.get(
    "/stats",
    response_model=ApiResponse[DashboardStatsPayload],
    status_code=http_status.HTTP_200_OK,
    summary="Tổng hợp KPI vận hành, tỷ lệ lỗi BM-02, doanh thu và cảnh báo tồn kho (Admin)",
    description=(
        "Tổng hợp bộ số liệu Dashboard quản trị: phân bổ 9 trạng thái vòng đời thiết bị (BR-02), "
        "cơ cấu xếp hạng chất lượng (A/B/C/REJECTED), tỷ lệ lỗi từng nhóm tiêu chí BM-02, "
        "chuỗi thời gian doanh thu bán lẻ & cơ cấu thanh toán, phiếu bảo hành đang mở và "
        "cảnh báo linh kiện dưới ngưỡng tồn kho tối thiểu (tận dụng Partial Index "
        "`idx_spare_parts_low_stock`). Chỉ dành cho vai trò ADMIN."
    ),
)
def get_dashboard_stats(
    current_user: Annotated[
        User,
        Depends(require_roles(UserRole.ADMIN)),
    ],
    db: Annotated[Session, Depends(get_db)],
    date_from: Annotated[
        date | None,
        Query(description="Ngày bắt đầu lọc số liệu (YYYY-MM-DD, tính từ 00:00:00)"),
    ] = None,
    date_to: Annotated[
        date | None,
        Query(description="Ngày kết thúc lọc số liệu (YYYY-MM-DD, tính trọn ngày)"),
    ] = None,
    low_stock_limit: Annotated[
        int,
        Query(ge=1, le=100, description="Số dòng linh kiện cảnh báo tồn kho tối đa trả về"),
    ] = 20,
) -> ApiResponse[DashboardStatsPayload]:
    """Endpoint thống kê KPI tổng quan chỉ dành cho ADMIN (BE-031, FR-12)."""
    _ = current_user
    payload = DashboardService.get_dashboard_stats(
        db,
        date_from=date_from,
        date_to=date_to,
        low_stock_limit=low_stock_limit,
    )
    return success_response(
        data=payload,
        message="Tổng hợp số liệu thống kê Dashboard thành công",
        code=http_status.HTTP_200_OK,
    )
