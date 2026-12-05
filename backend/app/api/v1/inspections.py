from typing import Annotated

from fastapi import APIRouter, Body, Depends, Response
from fastapi import status as http_status
from sqlalchemy.orm import Session

from app.api.deps import require_roles
from app.db.session import get_db
from app.models import User, UserRole
from app.schemas import (
    ApiResponse,
    ApprovePartsPayload,
    ApprovePartsRequest,
    CompleteRefurbishPayload,
    CompleteRefurbishRequest,
    InspectionRecordPayload,
    InspectionSubmitRequest,
    LockInspectionPayload,
    LockInspectionRequest,
    SellerDecisionPayload,
    SellerDecisionRequest,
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

_SELLER_DECISION_OPENAPI_EXAMPLES = {
    "seller_agreed_true": {
        "summary": "1. Người bán đồng ý giá thu mua (Cổng 2 -> WAITING_APPROVAL)",
        "value": {
            "seller_agreed": True,
            "note": "Người bán xác nhận mức giá đề xuất tại quầy thu mua",
        },
    },
    "seller_agreed_false": {
        "summary": "2. Người bán từ chối bán (Cổng 2 -> RETURNED_TO_SELLER)",
        "value": {
            "seller_agreed": False,
            "note": "Khách không đồng ý giá sau trừ chi phí thay linh kiện",
        },
    },
}


_APPROVE_PARTS_OPENAPI_EXAMPLES = {
    "approve_suggested_parts_default": {
        "summary": "1. Duyệt xuất kho mặc định theo suggested_part_id trên phiếu (SL=1)",
        "value": {
            "note": "Quản trị viên duyệt xuất kho linh kiện theo đúng đề xuất kỹ thuật viên",
        },
    },
    "approve_with_admin_override": {
        "summary": "2. Admin điều chỉnh mã linh kiện thay thế cho hạng mục CK08",
        "value": {
            "items": [
                {
                    "criteria_id": "CK08",
                    "part_id": "part-bat-ip14p-01",
                    "quantity": 1,
                }
            ],
            "note": "Điều chỉnh sang lô Pin chính hãng còn tồn kho",
        },
    },
}


_COMPLETE_REFURBISH_OPENAPI_EXAMPLES = {
    "complete_all_pending_default": {
        "summary": "1. Xác nhận hoàn tất toàn bộ linh kiện đã xuất kho trên phiếu (mặc định)",
        "value": {
            "note": "Đã thay pin chính hãng mới, kiểm tra sạc ổn định 100%, sẵn sàng khóa phiếu",
        },
    },
    "complete_selected_replacements": {
        "summary": "2. Xác nhận hoàn tất theo danh sách replacement_ids cụ thể",
        "value": {
            "replacement_ids": ["rep-11111111-2222-3333-4444-555555555555"],
            "note": "Hoàn tất thay thế cụm pin CK08 đạt chuẩn",
        },
    },
}


_LOCK_INSPECTION_OPENAPI_EXAMPLES = {
    "lock_after_refurbish": {
        "summary": "1. Khóa phiếu sau khi hoàn tất thay linh kiện (REFURBISHING -> LOCKED)",
        "value": {
            "final_retail_price": 15990000.00,
            "note": "Duyệt giá bán lẻ sau khi hoàn tất thay pin chính hãng, cấp QR Passport",
        },
    },
    "lock_direct_without_replacement": {
        "summary": "2. Khóa thẳng máy không cần thay linh kiện (WAITING_APPROVAL -> LOCKED)",
        "value": {
            "final_retail_price": 18290000.00,
            "note": "Máy nguyên bản Hạng A đạt 100 điểm, duyệt chốt giá và khóa bất biến",
        },
    },
}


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


@router.patch(
    "/{record_id}/seller-decision",
    response_model=ApiResponse[SellerDecisionPayload],
    status_code=http_status.HTTP_200_OK,
    summary="Ghi nhận quyết định người bán tại Cổng 2 (BR-02, TR-04)",
    description=(
        "Nhân viên kinh doanh hoặc Quản trị viên xác nhận người bán đồng ý hay từ chối giá "
        "thu mua: `seller_agreed = true -> WAITING_APPROVAL`, `seller_agreed = false -> "
        "RETURNED_TO_SELLER`. Từ chối HTTP 409 nếu máy đã bị loại REJECTED ở Cổng 1 hoặc "
        "không còn ở trạng thái `INSPECTING`."
    ),
)
def record_seller_decision(
    record_id: str,
    payload: Annotated[
        SellerDecisionRequest,
        Body(openapi_examples=_SELLER_DECISION_OPENAPI_EXAMPLES),
    ],
    current_user: Annotated[
        User,
        Depends(require_roles(UserRole.SALESPERSON, UserRole.ADMIN)),
    ],
    db: Annotated[Session, Depends(get_db)],
) -> ApiResponse[SellerDecisionPayload]:
    """Endpoint Cổng 2 ghi nhận seller_agreed dành cho SALESPERSON và ADMIN."""
    decision_payload = InspectionService.record_seller_decision(
        db,
        record_id=record_id,
        payload=payload,
        actor=current_user,
    )
    msg = (
        "Đã ghi nhận người bán đồng ý giá thu mua (chuyển WAITING_APPROVAL)"
        if decision_payload.seller_agreed
        else "Đã ghi nhận người bán từ chối bán (chuyển RETURNED_TO_SELLER)"
    )
    return success_response(
        data=decision_payload,
        message=msg,
        code=http_status.HTTP_200_OK,
    )


@router.post(
    "/{record_id}/approve-parts",
    response_model=ApiResponse[ApprovePartsPayload],
    status_code=http_status.HTTP_200_OK,
    summary="Duyệt xuất kho linh kiện nguyên tử tại Cổng 3 (BR-05)",
    description=(
        "Chỉ dành cho `ADMIN`. Đọc các hạng mục `FAIL_REPLACE` và `suggested_part_id` (hỗ trợ "
        "Admin điều chỉnh qua `items`), khóa các dòng `spare_parts` bằng `SELECT ... FOR UPDATE`, "
        "trừ tồn kho nguyên tử trong cùng ACID transaction, ghi `replacement_history` "
        "(`replaced_by = NULL`) và chuyển thiết bị từ `WAITING_APPROVAL -> REFURBISHING`. "
        "Nếu bất kỳ linh kiện nào thiếu tồn kho sẽ rollback toàn bộ và trả HTTP 409."
    ),
)
def approve_parts(
    record_id: str,
    current_user: Annotated[
        User,
        Depends(require_roles(UserRole.ADMIN)),
    ],
    db: Annotated[Session, Depends(get_db)],
    payload: Annotated[
        ApprovePartsRequest | None,
        Body(openapi_examples=_APPROVE_PARTS_OPENAPI_EXAMPLES),
    ] = None,
) -> ApiResponse[ApprovePartsPayload]:
    """Endpoint Cổng 3 xuất kho nguyên tử linh kiện thay thế chỉ dành cho ADMIN."""
    approve_payload = InspectionService.approve_parts(
        db,
        record_id=record_id,
        payload=payload or ApprovePartsRequest(),
        actor=current_user,
    )
    return success_response(
        data=approve_payload,
        message=(
            f"Đã duyệt xuất kho {approve_payload.total_units_issued} linh kiện "
            "(chuyển REFURBISHING)"
        ),
        code=http_status.HTTP_200_OK,
    )


@router.post(
    "/{record_id}/complete-refurbish",
    response_model=ApiResponse[CompleteRefurbishPayload],
    status_code=http_status.HTTP_200_OK,
    summary="Kỹ thuật viên xác nhận hoàn tất thay linh kiện & tính lại điểm/hạng (TR-05)",
    description=(
        "Chỉ dành cho `TECHNICIAN`. Khi thiết bị đang ở trạng thái `REFURBISHING`, ghi nhận "
        "`replacement_history.replaced_by` và thời điểm hoàn tất thay thế (`replaced_at`), hoàn "
        "điểm trừ cho các hạng mục đã thay đạt chuẩn, tính lại `OverallScore`/`OverallGrade` "
        "theo `BR-03` (ví dụ `88 -> 96` hoặc `88 -> 92` giữ Hạng `B` khi thay pin; giữ Hạng `C` "
        "khi thay mô-đun chức năng chính) và mở điều kiện để Quản trị viên khóa phiếu (`BE-024`)."
    ),
)
def complete_refurbish(
    record_id: str,
    current_user: Annotated[
        User,
        Depends(require_roles(UserRole.TECHNICIAN)),
    ],
    db: Annotated[Session, Depends(get_db)],
    payload: Annotated[
        CompleteRefurbishRequest | None,
        Body(openapi_examples=_COMPLETE_REFURBISH_OPENAPI_EXAMPLES),
    ] = None,
) -> ApiResponse[CompleteRefurbishPayload]:
    """Endpoint xác nhận hoàn tất thay linh kiện & tính lại điểm/hạng dành cho TECHNICIAN."""
    refurbish_payload = InspectionService.complete_refurbish(
        db,
        record_id=record_id,
        payload=payload or CompleteRefurbishRequest(),
        actor=current_user,
    )
    msg = (
        f"Đã xác nhận hoàn tất thay linh kiện (điểm {refurbish_payload.previous_overall_score}"
        f" -> {refurbish_payload.overall_score}, Hạng {refurbish_payload.overall_grade.value})"
        if refurbish_payload.is_refurbish_completed
        else (
            f"Đã xác nhận {refurbish_payload.completed_replacements}/"
            f"{refurbish_payload.total_replacements} linh kiện thay thế "
            f"(điểm {refurbish_payload.overall_score}, "
            f"Hạng {refurbish_payload.overall_grade.value})"
        )
    )
    return success_response(
        data=refurbish_payload,
        message=msg,
        code=http_status.HTTP_200_OK,
    )


@router.post(
    "/{record_id}/lock",
    response_model=ApiResponse[LockInspectionPayload],
    status_code=http_status.HTTP_200_OK,
    summary="Admin chốt giá bán lẻ, khóa bất biến phiếu & sinh token QR 64 ký tự (BR-04, BR-06)",
    description=(
        "Chỉ dành cho `ADMIN`. Hỗ trợ cả 2 nhánh hợp lệ theo `BR-02`/`TR-05`: "
        "(1) `WAITING_APPROVAL -> LOCKED` khi phiếu có 0 hạng mục `FAIL_REPLACE`; "
        "(2) `REFURBISHING -> LOCKED` sau khi Kỹ thuật viên đã hoàn tất `POST /complete-refurbish` "
        "(toàn bộ `replacement_history.replaced_by IS NOT NULL`). "
        "Chốt `final_retail_price`, đặt `is_locked = true` kích hoạt bảo vệ bất biến trên cả "
        "3 bảng (`inspection_records`, `inspection_details`, `replacement_history`), sinh ngay "
        "token `qr_code` ngẫu nhiên 64 ký tự hex (`secrets.token_hex(32)`) và ghi `audit_logs`."
    ),
)
def lock_inspection(
    record_id: str,
    payload: Annotated[
        LockInspectionRequest,
        Body(openapi_examples=_LOCK_INSPECTION_OPENAPI_EXAMPLES),
    ],
    current_user: Annotated[
        User,
        Depends(require_roles(UserRole.ADMIN)),
    ],
    db: Annotated[Session, Depends(get_db)],
) -> ApiResponse[LockInspectionPayload]:
    """Endpoint chốt giá bán lẻ, khóa bất biến phiếu & cấp QR Passport chỉ dành cho ADMIN."""
    lock_payload = InspectionService.lock_inspection(
        db,
        record_id=record_id,
        payload=payload,
        actor=current_user,
    )
    return success_response(
        data=lock_payload,
        message=(
            "Đã khóa bất biến phiếu kiểm định và cấp token QR Passport 64 ký tự "
            "(chuyển LOCKED)"
        ),
        code=http_status.HTTP_200_OK,
    )
