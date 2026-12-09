from typing import Annotated

from fastapi import APIRouter, Depends, Path, Query
from fastapi import status as http_status
from sqlalchemy.orm import Session

from app.api.deps import require_roles
from app.db.session import get_db
from app.models import User, UserRole
from app.schemas import (
    ApiResponse,
    CriteriaListPayload,
    InspectionCriterionPayload,
    InspectionCriterionUpdateRequest,
    success_response,
)
from app.services import CriteriaService

router = APIRouter(prefix="/criteria", tags=["Technical Inspection (BM-02)"])


@router.get(
    "",
    response_model=ApiResponse[CriteriaListPayload],
    status_code=http_status.HTTP_200_OK,
    summary="Danh mục 25 tiêu chí kiểm định kỹ thuật BM-02 (CK01–CK25)",
    description=(
        "Trả về danh sách tiêu chí kiểm định chuẩn BM-02 sắp xếp theo `display_order` "
        "(hỗ trợ lọc tùy chọn theo `group_name` hoặc `is_critical`)."
    ),
)
def list_criteria(
    current_user: Annotated[
        User,
        Depends(require_roles(UserRole.ADMIN, UserRole.SALESPERSON, UserRole.TECHNICIAN)),
    ],
    db: Annotated[Session, Depends(get_db)],
    group_name: Annotated[
        str | None,
        Query(max_length=50, description="Tùy chọn lọc theo nhóm hạng mục BM-02"),
    ] = None,
    is_critical: Annotated[
        bool | None,
        Query(description="Tùy chọn lọc riêng tiêu chí điểm liệt (ví dụ CK25)"),
    ] = None,
) -> ApiResponse[CriteriaListPayload]:
    """Endpoint đọc danh mục 25 tiêu chí BM-02 dành cho mọi vai trò đã xác thực."""
    _ = current_user
    criteria_payload = CriteriaService.list_criteria(
        db,
        group_name=group_name,
        is_critical=is_critical,
    )
    return success_response(
        data=criteria_payload,
        message="Lấy danh mục tiêu chí kiểm định BM-02 thành công",
        code=http_status.HTTP_200_OK,
    )


@router.patch(
    "/{criteria_id}",
    response_model=ApiResponse[InspectionCriterionPayload],
    status_code=http_status.HTTP_200_OK,
    summary="Cập nhật khung điểm & tiêu chuẩn đạt cho tiêu chí BM-02 (ADMIN)",
    description=(
        "Chỉ `ADMIN` được chỉnh sửa tên tiêu chí, tiêu chuẩn đạt, khung điểm trừ "
        "(`0 <= min_deduction <= max_deduction <= 100`, vi phạm trả HTTP 422) hoặc cờ "
        "điểm liệt `is_critical`, kèm ghi nhật ký đối soát `CRITERIA_UPDATE`."
    ),
)
def update_criterion(
    criteria_id: Annotated[
        str,
        Path(min_length=2, max_length=10, description="Mã tiêu chí BM-02 (ví dụ CK01..CK25)"),
    ],
    payload: InspectionCriterionUpdateRequest,
    current_user: Annotated[User, Depends(require_roles(UserRole.ADMIN))],
    db: Annotated[Session, Depends(get_db)],
) -> ApiResponse[InspectionCriterionPayload]:
    """Endpoint cập nhật cấu hình 1 tiêu chí BM-02 chỉ dành cho ADMIN."""
    updated = CriteriaService.update_criterion(
        db,
        criteria_id,
        payload,
        actor=current_user,
    )
    return success_response(
        data=updated,
        message="Cập nhật tiêu chí kiểm định thành công",
        code=http_status.HTTP_200_OK,
    )
