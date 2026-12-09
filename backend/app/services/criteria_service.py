from typing import Any

from sqlalchemy.orm import Session

from app.core.exceptions import NotFoundError, UnprocessableEntityError
from app.models import AuditLog, User
from app.models.common import generate_uuid_str
from app.repositories import CriteriaRepository
from app.schemas.criteria import (
    CriteriaListPayload,
    InspectionCriterionPayload,
    InspectionCriterionUpdateRequest,
)


class CriteriaService:
    """Service nghiệp vụ danh mục 25 tiêu chí kiểm định kỹ thuật BM-02."""

    @staticmethod
    def list_criteria(
        session: Session,
        *,
        group_name: str | None = None,
        is_critical: bool | None = None,
    ) -> CriteriaListPayload:
        """Lấy toàn bộ hoặc lọc danh mục tiêu chí BM-02 theo nhóm / điểm liệt."""
        criteria = CriteriaRepository.list_criteria(
            session,
            group_name=group_name,
            is_critical=is_critical,
        )
        items = [InspectionCriterionPayload.model_validate(item) for item in criteria]
        return CriteriaListPayload(
            form_code="BM-02",
            total=len(items),
            items=items,
        )

    @staticmethod
    def update_criterion(
        session: Session,
        criteria_id: str,
        payload: InspectionCriterionUpdateRequest,
        *,
        actor: User,
    ) -> InspectionCriterionPayload:
        """Cập nhật cấu hình khung điểm và tiêu chuẩn đạt cho một tiêu chí BM-02 (ADMIN-only)."""
        normalized_id = criteria_id.strip().upper()
        criterion = CriteriaRepository.get_criterion_for_update(session, normalized_id)
        if criterion is None:
            raise NotFoundError(
                f"Không tìm thấy tiêu chí kiểm định '{normalized_id}' trong danh mục BM-02",
                errors=[
                    {
                        "field": "criteria_id",
                        "message": "Tiêu chí kiểm định không tồn tại",
                        "type": "criterion_not_found",
                    }
                ],
            )

        next_name = (
            payload.criteria_name if payload.criteria_name is not None else criterion.criteria_name
        )
        next_standard = (
            payload.pass_standard if payload.pass_standard is not None else criterion.pass_standard
        )
        next_min = (
            payload.min_deduction if payload.min_deduction is not None else criterion.min_deduction
        )
        next_max = (
            payload.max_deduction if payload.max_deduction is not None else criterion.max_deduction
        )
        next_critical = (
            payload.is_critical if payload.is_critical is not None else criterion.is_critical
        )

        if next_min < 0 or next_max < next_min:
            raise UnprocessableEntityError(
                "Khung điểm trừ không hợp lệ: điểm trừ tối đa phải lớn hơn hoặc bằng "
                "điểm trừ tối thiểu (0 <= min_deduction <= max_deduction)",
                errors=[
                    {
                        "field": "max_deduction",
                        "message": (
                            f"Điểm trừ tối đa ({next_max}) không được nhỏ hơn "
                            f"điểm trừ tối thiểu ({next_min})"
                        ),
                        "type": "invalid_deduction_bounds",
                    }
                ],
            )

        changes: dict[str, dict[str, Any]] = {}
        if next_name != criterion.criteria_name:
            changes["criteria_name"] = {"before": criterion.criteria_name, "after": next_name}
            criterion.criteria_name = next_name
        if next_standard != criterion.pass_standard:
            changes["pass_standard"] = {
                "before": criterion.pass_standard,
                "after": next_standard,
            }
            criterion.pass_standard = next_standard
        if next_min != criterion.min_deduction:
            changes["min_deduction"] = {"before": criterion.min_deduction, "after": next_min}
            criterion.min_deduction = next_min
        if next_max != criterion.max_deduction:
            changes["max_deduction"] = {"before": criterion.max_deduction, "after": next_max}
            criterion.max_deduction = next_max
        if next_critical != criterion.is_critical:
            changes["is_critical"] = {"before": criterion.is_critical, "after": next_critical}
            criterion.is_critical = next_critical

        audit_log = AuditLog(
            log_id=generate_uuid_str(),
            actor_id=actor.user_id,
            action="CRITERIA_UPDATE",
            entity_name="inspection_criteria",
            entity_id=criterion.criteria_id,
            payload_json={
                "criteria_id": criterion.criteria_id,
                "group_name": criterion.group_name,
                "criteria_name": criterion.criteria_name,
                "changes": changes,
            },
        )
        CriteriaRepository.add_audit_log(session, audit_log)
        session.commit()
        session.refresh(criterion)
        return InspectionCriterionPayload.model_validate(criterion)
