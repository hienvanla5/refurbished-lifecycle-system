from sqlalchemy.orm import Session

from app.repositories import CriteriaRepository
from app.schemas.criteria import CriteriaListPayload, InspectionCriterionPayload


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
