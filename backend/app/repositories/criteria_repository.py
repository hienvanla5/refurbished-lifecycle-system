from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import InspectionCriterion


class CriteriaRepository:
    """Repository SQLAlchemy truy vấn danh mục 25 tiêu chí kiểm định BM-02."""

    @staticmethod
    def list_criteria(
        session: Session,
        *,
        group_name: str | None = None,
        is_critical: bool | None = None,
    ) -> list[InspectionCriterion]:
        """Lấy danh mục tiêu chí BM-02 sắp xếp tăng dần theo display_order."""
        stmt = select(InspectionCriterion)
        if group_name is not None and group_name.strip():
            stmt = stmt.where(InspectionCriterion.group_name == group_name.strip())
        if is_critical is not None:
            stmt = stmt.where(InspectionCriterion.is_critical.is_(is_critical))
        stmt = stmt.order_by(
            InspectionCriterion.display_order.asc(),
            InspectionCriterion.criteria_id.asc(),
        )
        return list(session.scalars(stmt).all())
