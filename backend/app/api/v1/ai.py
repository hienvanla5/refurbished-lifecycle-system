from __future__ import annotations

from collections.abc import Callable
from typing import Annotated

from fastapi import APIRouter, Body, Depends, status
from sqlalchemy.orm import Session

from app.api.deps import require_roles
from app.db.session import get_db
from app.models import User, UserRole
from app.schemas import (
    AIDiagnoseRequest,
    AIDiagnoseResponsePayload,
    ApiResponse,
    success_response,
)
from app.services.ai_assistant_service import (
    FALLBACK_BANNER_MESSAGE,
    AIAssistantService,
)
from app.services.llm_client import BaseLLMClient

router = APIRouter(prefix="/ai", tags=["AI Technical Assistant"])

_AI_DIAGNOSE_OPENAPI_EXAMPLES = {
    "charging_ic_symptom": {
        "summary": "1. Chẩn đoán lỗi sạc / ăn dòng IC U2 trên iPhone 14 Pro",
        "value": {
            "device_id": "dev-41f82c10-89ab-4d12-9011-77e812094501",
            "symptom": (
                "Máy ăn dòng chờ 0.12A khi cấp nguồn, sạc chập chờn không nhận sạc nhanh "
                "và nóng nhẹ gần khu vực IC sạc U2."
            ),
            "focus_criteria_id": "CK10",
            "failed_criteria": [
                {
                    "criteria_id": "CK08",
                    "result_status": "FAIL_REPLACE",
                    "note": "Dung lượng pin còn 76%",
                },
                {
                    "criteria_id": "CK10",
                    "result_status": "FAIL_REPLACE",
                    "note": "Cổng sạc chập chờn, ăn dòng chờ",
                },
            ],
        },
    },
    "screen_out_of_stock_case": {
        "summary": "2. Chẩn đoán sọc màn hình iPhone 15 Pro Max (cảnh báo linh kiện hết hàng)",
        "value": {
            "device_id": "dev-41f82c10-89ab-4d12-9011-77e812094502",
            "symptom": "Màn hình có sọc xanh dọc cạnh phải, cảm ứng góc dưới phản hồi chậm.",
            "focus_criteria_id": "CK04",
            "preferred_category": "MAN_HINH",
            "failed_criteria": [
                {
                    "criteria_id": "CK04",
                    "result_status": "FAIL_REPLACE",
                    "note": "Sọc xanh hiển thị",
                }
            ],
        },
    },
}


def get_ai_llm_client_factory() -> Callable[[], BaseLLMClient] | None:
    """Dependency cung cấp LLM client factory (mặc định None để đọc cấu hình từ backend/.env)."""
    return None


@router.post(
    "/diagnose",
    status_code=status.HTTP_200_OK,
    response_model=ApiResponse[AIDiagnoseResponsePayload],
    summary="Trợ lý AI chẩn đoán lỗi phần cứng & tra kho linh kiện tương thích (AI-009, AI-010)",
    description=(
        "Chạy vòng lặp LLM Function Calling 6 bước (RBAC: chỉ TECHNICIAN) với ngưỡng timeout "
        "cứng 5.0 giây. Tự động nạp ngữ cảnh dòng máy & hạng mục BM-02 lỗi từ PostgreSQL, "
        "ép gọi công cụ search_compatible_spare_parts, hậu kiểm chống bịa mã part_code và "
        "kích hoạt Fallback truy vấn kho trực tiếp khi dịch vụ LLM gián đoạn hoặc quá 5 giây."
    ),
)
def diagnose_hardware_issue(
    payload: Annotated[
        AIDiagnoseRequest,
        Body(openapi_examples=_AI_DIAGNOSE_OPENAPI_EXAMPLES),
    ],
    db: Annotated[Session, Depends(get_db)],
    _current_user: Annotated[User, Depends(require_roles(UserRole.TECHNICIAN))],
    llm_client_factory: Annotated[
        Callable[[], BaseLLMClient] | None,
        Depends(get_ai_llm_client_factory),
    ],
) -> ApiResponse[AIDiagnoseResponsePayload]:
    result = AIAssistantService.diagnose(
        db,
        payload,
        llm_client_factory=llm_client_factory,
    )
    message = (
        FALLBACK_BANNER_MESSAGE
        if result.is_fallback
        else "Chẩn đoán kỹ thuật và tra cứu linh kiện tương thích thành công"
    )
    return success_response(
        data=result,
        message=message,
        code=status.HTTP_200_OK,
    )
