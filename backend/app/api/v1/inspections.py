from typing import Annotated

from fastapi import APIRouter, Body, Depends, Response
from fastapi import status as http_status
from sqlalchemy.orm import Session

from app.api.deps import require_roles
from app.db.session import get_db
from app.models import User, UserRole
from app.schemas import (
    ApiResponse,
    InspectionRecordPayload,
    InspectionSubmitRequest,
    success_response,
)
from app.services import InspectionService

router = APIRouter(prefix="/inspections", tags=["Technical Inspection (BM-02)"])

_SAMPLE_DETAILS_25 = [
    {
        "criteria_id": f"CK{idx:02d}",
        "result_status": (
            "DEGRADED" if idx == 1 else ("FAIL_REPLACE" if idx == 8 else "PASS")
        ),
        "deducted_points": 4 if idx == 1 else (8 if idx == 8 else 0),
        **(
            {
                "note": "Trầy xước nhẹ khung viền",
                "evidence_image_url": "/uploads/defects/sample-ck01.jpg",
            }
            if idx == 1
            else (
                {
                    "suggested_part_id": "part-bat-ip14p-01",
                    "note": "Pin còn 79%, cần thay pin mới",
                    "evidence_image_url": "/uploads/defects/sample-ck08.jpg",
                }
                if idx == 8
                else {}
            )
        ),
    }
    for idx in range(1, 26)
]

_SUBMIT_INSPECTION_OPENAPI_EXAMPLES = {
    "standard_25_items_with_battery": {
        "summary": "1. Nộp đủ 25 hạng mục BM-02 kèm linh kiện đề xuất Pin CK08",
        "description": "Đạt Cổng 1 (Score=88, Grade=B); giữ INSPECTING chờ Cổng 2.",
        "value": {
            "device_id": "dev-41f82c10-89ab-4d12-9011-77e812094501",
            "client_offline_id": "room-draft-20261204-001",
            "details": _SAMPLE_DETAILS_25,
        },
    }
}


@router.post(
    "",
    response_model=ApiResponse[InspectionRecordPayload],
    status_code=http_status.HTTP_201_CREATED,
    responses={
        http_status.HTTP_200_OK: {
            "model": ApiResponse[InspectionRecordPayload],
            "description": "Đồng bộ ngoại tuyến idempotent trả lại phiếu đã lưu (TR-03)",
        }
    },
    summary="Nộp phiếu kiểm định BM-02 (25/25 tiêu chí), chấm điểm/giá & Cổng 1",
    description=(
        "Kỹ thuật viên nộp đủ 25/25 tiêu chí `CK01–CK25` (kèm `suggested_part_id` cho mục "
        "`FAIL_REPLACE`). Backend đảm bảo idempotent theo `client_offline_id` (`TR-03`), tự tính "
        "`OverallScore`/`OverallGrade`/`SuggestedPrice` (`BR-03`), và xử lý Cổng 1 "
        "(`REJECTED -> RETURNED_TO_SELLER`, `TR-04`)."
    ),
)
def submit_inspection(
    payload: Annotated[
        InspectionSubmitRequest,
        Body(openapi_examples=_SUBMIT_INSPECTION_OPENAPI_EXAMPLES),
    ],
    response: Response,
    current_user: Annotated[
        User,
        Depends(require_roles(UserRole.TECHNICIAN)),
    ],
    db: Annotated[Session, Depends(get_db)],
) -> ApiResponse[InspectionRecordPayload]:
    """Endpoint nộp phiếu kiểm định BM-02 chỉ dành cho vai trò TECHNICIAN."""
    record_payload, is_replay = InspectionService.submit_inspection(
        db,
        payload=payload,
        actor=current_user,
    )
    if is_replay:
        response.status_code = http_status.HTTP_200_OK
        return success_response(
            data=record_payload,
            message="Phiếu kiểm định đã được đồng bộ trước đó (idempotent)",
            code=http_status.HTTP_200_OK,
        )

    msg = (
        "Lưu phiếu kiểm định thành công (Cổng 1: REJECTED -> hoàn trả người bán)"
        if record_payload.is_rejected
        else "Lưu phiếu kiểm định BM-02 thành công"
    )
    return success_response(
        data=record_payload,
        message=msg,
        code=http_status.HTTP_201_CREATED,
    )


@router.get(
    "/{record_id}",
    response_model=ApiResponse[InspectionRecordPayload],
    status_code=http_status.HTTP_200_OK,
    summary="Chi tiết phiếu kiểm định BM-02, điểm trừ & linh kiện đề xuất",
    description=(
        "Trả về đầy đủ thông tin phiếu kiểm định, điểm/hạng/giá đề xuất và toàn bộ "
        "25 hạng mục BM-02 kèm thông tin linh kiện kho đề xuất `suggested_part`."
    ),
)
def get_inspection_detail(
    record_id: str,
    current_user: Annotated[
        User,
        Depends(require_roles(UserRole.ADMIN, UserRole.SALESPERSON, UserRole.TECHNICIAN)),
    ],
    db: Annotated[Session, Depends(get_db)],
) -> ApiResponse[InspectionRecordPayload]:
    """Endpoint xem chi tiết phiếu kiểm định dành cho mọi vai trò đã xác thực."""
    _ = current_user
    record_payload = InspectionService.get_inspection_detail(db, record_id=record_id)
    return success_response(
        data=record_payload,
        message="Lấy chi tiết phiếu kiểm định thành công",
        code=http_status.HTTP_200_OK,
    )
