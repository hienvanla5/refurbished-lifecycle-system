from __future__ import annotations

from collections.abc import Sequence

from sqlalchemy.orm import Session

from app.core.exceptions import NotFoundError
from app.models import InspectionResultStatus
from app.repositories.criteria_repository import CriteriaRepository
from app.repositories.device_repository import DeviceRepository
from app.repositories.inspection_repository import InspectionRepository
from app.schemas.ai import (
    DeviceDiagnosticContext,
    FailedCriterionContextItem,
    FailedCriterionInput,
    FailedCriterionStatus,
)

MAX_SYSTEM_PROMPT_WORDS = 250
MAX_AI_RESPONSE_WORDS = 250

_FAILED_RESULT_STATUSES: frozenset[str] = frozenset(
    {
        InspectionResultStatus.DEGRADED.value,
        InspectionResultStatus.FAIL_REPLACE.value,
    }
)

_EMPTY_FAILED_CRITERIA_TEXT = (
    "Chưa ghi nhận hạng mục lỗi cụ thể (chẩn đoán theo triệu chứng kỹ thuật viên mô tả)"
)

_SYSTEM_PROMPT_TEMPLATE = (
    "Bạn là chuyên gia kỹ thuật chẩn đoán và sửa chữa phần cứng thiết bị di động "
    "(Smartphone và Tablet hỗ trợ SIM) tại hệ thống kiểm định thiết bị cũ.\n"
    "Ngữ cảnh thiết bị hiện tại: Dòng máy {model_name} (Mã model_id: {model_id}), "
    "các hạng mục BM-02 đang ghi nhận lỗi: {failed_criteria_list}.\n"
    "Nhiệm vụ của bạn gồm 2 phần:\n"
    "1. Phân tích nguyên nhân kỹ thuật theo triệu chứng hoặc mã lỗi IC/Mainboard; "
    "đề xuất trình tự đo kiểm nhanh (điện áp, tổng trở, dòng tiêu thụ).\n"
    "2. BẮT BUỘC gọi công cụ search_compatible_spare_parts để kiểm tra linh kiện "
    "tương thích có trong kho trước khi đề xuất thay thế.\n"
    "Nguyên tắc ràng buộc nghiêm ngặt:\n"
    "- Chỉ được phép đề xuất part_code, tên linh kiện và đơn giá trả về từ "
    "search_compatible_spare_parts; tuyệt đối không tự suy diễn mã linh kiện ngoài CSDL.\n"
    "- Nếu linh kiện trong kho có stock_quantity = 0, phải cảnh báo rõ tình trạng "
    "HẾT HÀNG để kỹ thuật viên báo quản lý nhập bổ sung.\n"
    "- Trình bày bằng tiếng Việt chuyên ngành rõ ràng, cô đọng (70-120 từ, "
    "tối đa 250 từ) cho màn hình điện thoại."
)


def count_words(text: str) -> int:
    """Đếm số từ tách theo khoảng trắng phục vụ kiểm tra ràng buộc <= 250 từ."""
    return len(text.split())


def _format_full_model_name(brand: str, model_name: str, storage_capacity: str) -> str:
    clean_brand = brand.strip()
    clean_model = model_name.strip()
    clean_storage = storage_capacity.strip()
    if clean_model.lower().startswith(clean_brand.lower()):
        base = clean_model
    else:
        base = f"{clean_brand} {clean_model}".strip()
    if clean_storage and clean_storage.lower() not in base.lower():
        return f"{base} {clean_storage}".strip()
    return base


class AIContextService:
    """Nạp ngữ cảnh thiết bị & các tiêu chí BM-02 lỗi từ PostgreSQL cho Trợ lý AI (AI-005)."""

    @staticmethod
    def load_device_context(
        session: Session,
        *,
        device_id: str,
        inline_failed_criteria: Sequence[FailedCriterionInput] | None = None,
    ) -> DeviceDiagnosticContext:
        """Truy vấn DeviceModel và hợp nhất lỗi BM-02 từ DB + checklist đang chấm dở (0 PII)."""
        device = DeviceRepository.get_device_with_model(session, device_id)
        if device is None:
            raise NotFoundError("Không tìm thấy thiết bị để nạp ngữ cảnh chẩn đoán AI")

        model = device.device_model
        full_model_name = _format_full_model_name(
            model.brand,
            model.model_name,
            model.storage_capacity,
        )

        # 1. Nạp các hạng mục DEGRADED / FAIL_REPLACE từ phiếu kiểm định gần nhất (nếu đã có)
        merged: dict[str, tuple[int, FailedCriterionContextItem]] = {}
        has_db_items = False
        latest_record = InspectionRepository.get_latest_record_by_device_id(
            session,
            device.device_id,
        )
        if latest_record is not None:
            details = InspectionRepository.list_details_by_record_id(
                session,
                latest_record.record_id,
            )
            for detail in details:
                if detail.result_status not in _FAILED_RESULT_STATUSES:
                    continue
                criterion = detail.criterion
                display_order = criterion.display_order if criterion is not None else 999
                status_value: FailedCriterionStatus = (
                    "FAIL_REPLACE"
                    if detail.result_status == InspectionResultStatus.FAIL_REPLACE.value
                    else "DEGRADED"
                )
                merged[detail.criteria_id] = (
                    display_order,
                    FailedCriterionContextItem(
                        criteria_id=detail.criteria_id,
                        criteria_name=(
                            criterion.criteria_name
                            if criterion is not None
                            else detail.criteria_id
                        ),
                        group_name=criterion.group_name if criterion is not None else "Khác",
                        result_status=status_value,
                        is_critical=bool(criterion.is_critical) if criterion is not None else False,
                        note=detail.note,
                    ),
                )
                has_db_items = True

        # 2. Hợp nhất các hạng mục lỗi đang chấm dở trên Android checklist (ưu tiên mới nhất)
        has_inline_items = False
        if inline_failed_criteria:
            unique_ids = list(dict.fromkeys(item.criteria_id for item in inline_failed_criteria))
            criteria_rows = CriteriaRepository.list_criteria_by_ids(session, unique_ids)
            criteria_by_id = {row.criteria_id: row for row in criteria_rows}

            for item in inline_failed_criteria:
                criterion = criteria_by_id.get(item.criteria_id)
                if criterion is None:
                    continue
                existing = merged.get(item.criteria_id)
                effective_note = item.note if item.note is not None else (
                    existing[1].note if existing is not None else None
                )
                merged[item.criteria_id] = (
                    criterion.display_order,
                    FailedCriterionContextItem(
                        criteria_id=criterion.criteria_id,
                        criteria_name=criterion.criteria_name,
                        group_name=criterion.group_name,
                        result_status=item.result_status,
                        is_critical=bool(criterion.is_critical),
                        note=effective_note,
                    ),
                )
                has_inline_items = True

        ordered_items = [
            entry[1]
            for entry in sorted(
                merged.values(),
                key=lambda pair: (pair[0], pair[1].criteria_id),
            )
        ]

        if has_db_items and has_inline_items:
            context_source = "merged"
        elif has_inline_items:
            context_source = "inline_checklist"
        elif has_db_items:
            context_source = "latest_inspection"
        else:
            context_source = "none"

        return DeviceDiagnosticContext(
            device_id=device.device_id,
            receipt_code=device.receipt_code,
            device_status=device.status,
            model_id=model.model_id,
            device_type=model.device_type,
            brand=model.brand,
            model_name=model.model_name,
            storage_capacity=model.storage_capacity,
            full_model_name=full_model_name,
            failed_criteria=ordered_items,
            context_source=context_source,
        )


class SystemPromptBuilder:
    """Sinh System Prompt chuyên gia phần cứng gắn ràng buộc chống suy diễn <= 250 từ (AI-006)."""

    @classmethod
    def build(cls, context: DeviceDiagnosticContext) -> str:
        """Ghép ngữ cảnh thiết bị vào System Prompt chuẩn và bảo đảm tổng từ <= 250."""
        base_without_criteria = _SYSTEM_PROMPT_TEMPLATE.format(
            model_name=context.full_model_name,
            model_id=context.model_id,
            failed_criteria_list="",
        )
        base_words = count_words(base_without_criteria)
        budget_words = max(1, MAX_SYSTEM_PROMPT_WORDS - base_words)

        failed_summary = cls._format_failed_criteria(
            context.failed_criteria,
            budget_words=budget_words,
        )
        prompt = _SYSTEM_PROMPT_TEMPLATE.format(
            model_name=context.full_model_name,
            model_id=context.model_id,
            failed_criteria_list=failed_summary,
        )

        # Lớp bảo vệ cuối nếu model_name bất thường quá dài khiến prompt vượt 250 từ
        if count_words(prompt) > MAX_SYSTEM_PROMPT_WORDS:
            compact_model = " ".join(context.full_model_name.split()[:8])
            compact_base = _SYSTEM_PROMPT_TEMPLATE.format(
                model_name=compact_model,
                model_id=context.model_id,
                failed_criteria_list="",
            )
            compact_budget = max(4, MAX_SYSTEM_PROMPT_WORDS - count_words(compact_base))
            prompt = _SYSTEM_PROMPT_TEMPLATE.format(
                model_name=compact_model,
                model_id=context.model_id,
                failed_criteria_list=cls._format_compact_codes(
                    context.failed_criteria,
                    budget_words=compact_budget,
                ),
            )
        return prompt

    @classmethod
    def _format_failed_criteria(
        cls,
        items: Sequence[FailedCriterionContextItem],
        *,
        budget_words: int,
    ) -> str:
        if not items:
            if count_words(_EMPTY_FAILED_CRITERIA_TEXT) <= budget_words:
                return _EMPTY_FAILED_CRITERIA_TEXT
            return "Chưa ghi nhận mục lỗi"

        # Ưu tiên dạng đầy đủ tên hạng mục khi vừa ngân sách từ (<= 250 từ toàn prompt)
        detailed_parts = [
            f"{item.criteria_id} ({item.criteria_name} - {item.result_status})"
            for item in items
        ]
        detailed_text = "; ".join(detailed_parts)
        if count_words(detailed_text) <= budget_words:
            return detailed_text

        # Chế độ gọn 1: bỏ nhãn trạng thái dài, giữ mã + tên ngắn
        medium_parts = [f"{item.criteria_id} ({item.criteria_name})" for item in items]
        medium_text = "; ".join(medium_parts)
        if count_words(medium_text) <= budget_words:
            return medium_text

        # Chế độ gọn 2: chỉ giữ mã tiêu chí BM-02 + phần dư nếu lỗi quá nhiều hạng mục
        return cls._format_compact_codes(items, budget_words=budget_words)

    @staticmethod
    def _format_compact_codes(
        items: Sequence[FailedCriterionContextItem],
        *,
        budget_words: int,
    ) -> str:
        if not items:
            return "Chưa ghi nhận"
        codes = [item.criteria_id for item in items]
        full_codes = ", ".join(codes)
        if count_words(full_codes) <= budget_words:
            return full_codes

        kept: list[str] = []
        for idx, code in enumerate(codes):
            remaining = len(codes) - (idx + 1)
            suffix = f" (+{remaining} mục)" if remaining > 0 else ""
            candidate = ", ".join([*kept, code]) + suffix
            if count_words(candidate) > budget_words:
                break
            kept.append(code)

        if not kept:
            return f"{codes[0]} (+{len(codes) - 1} mục)"
        remaining = len(codes) - len(kept)
        return ", ".join(kept) + (f" (+{remaining} mục)" if remaining > 0 else "")
