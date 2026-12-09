from datetime import date
from typing import Annotated

from fastapi import APIRouter, Depends, Query
from fastapi import status as http_status
from sqlalchemy.orm import Session

from app.api.deps import require_roles
from app.db.session import get_db
from app.models import User, UserRole
from app.schemas import ApiResponse, AuditLogListPayload, success_response
from app.services import AuditLogService

router = APIRouter(prefix="/audit-logs", tags=["Audit Logs"])


@router.get(
    "",
    response_model=ApiResponse[AuditLogListPayload],
    status_code=http_status.HTTP_200_OK,
    summary="Tra cứu nhật ký thao tác đối soát trách nhiệm (ADMIN)",
    description=(
        "Chỉ `ADMIN` được tra cứu nhật ký thao tác (`audit_logs`) có phân trang và bộ lọc "
        "theo hành động, đối tượng dữ liệu, nhân sự thực hiện, khoảng ngày hoặc từ khóa; "
        "mọi dữ liệu PII/bí mật trong `payload_json` đều được làm sạch trước khi trả về."
    ),
)
def list_audit_logs(
    current_user: Annotated[User, Depends(require_roles(UserRole.ADMIN))],
    db: Annotated[Session, Depends(get_db)],
    page: Annotated[int, Query(ge=1, description="Trang hiện tại (bắt đầu từ 1)")] = 1,
    page_size: Annotated[int, Query(ge=1, le=100, description="Số bản ghi mỗi trang")] = 20,
    action: Annotated[
        str | None,
        Query(max_length=50, description="Lọc theo mã hành động (vd: INSPECTION_LOCK)"),
    ] = None,
    entity_name: Annotated[
        str | None,
        Query(max_length=50, description="Lọc theo đối tượng dữ liệu (vd: device_models)"),
    ] = None,
    actor_id: Annotated[
        str | None,
        Query(max_length=36, description="Lọc theo mã tài khoản nhân sự thực hiện"),
    ] = None,
    date_from: Annotated[
        date | None,
        Query(description="Từ ngày (YYYY-MM-DD)"),
    ] = None,
    date_to: Annotated[
        date | None,
        Query(description="Đến ngày (YYYY-MM-DD)"),
    ] = None,
    search: Annotated[
        str | None,
        Query(
            max_length=100,
            description="Tìm theo tên nhân sự, tên đăng nhập, mã đối tượng hoặc chi tiết thay đổi",
        ),
    ] = None,
) -> ApiResponse[AuditLogListPayload]:
    """Endpoint tra cứu nhật ký thao tác hệ thống chỉ dành cho ADMIN."""
    _ = current_user
    payload = AuditLogService.list_audit_logs(
        db,
        page=page,
        page_size=page_size,
        action=action,
        entity_name=entity_name,
        actor_id=actor_id,
        date_from=date_from,
        date_to=date_to,
        search=search,
    )
    return success_response(
        data=payload,
        message="Lấy nhật ký hệ thống thành công",
        code=http_status.HTTP_200_OK,
    )
