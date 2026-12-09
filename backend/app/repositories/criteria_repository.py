from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import AuditLog, InspectionCriterion


class CriteriaRepository:
    """Repository SQLAlchemy truy vấn danh mục 25 tiêu chí kiểm định BM-02."""

    @staticmethod
    def get_criterion_for_update(
        session: Session,
        criteria_id: str,
    ) -> InspectionCriterion | None:
        """Khóa hàng tiêu chí kiểm định bằng SELECT ... FOR UPDATE trước khi cập nhật."""
        stmt = (
            select(InspectionCriterion)
            .where(InspectionCriterion.criteria_id == criteria_id)
            .with_for_update(of=InspectionCriterion)
            .execution_options(populate_existing=True)
        )
        return session.scalar(stmt)

    @staticmethod
    def add_audit_log(session: Session, audit_log: AuditLog) -> AuditLog:
        session.add(audit_log)
        return audit_log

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

    @staticmethod
    def list_criteria_by_ids(
        session: Session,
        criteria_ids: list[str],
    ) -> list[InspectionCriterion]:
        """Tải danh sách tiêu chí BM-02 theo tập mã criteria_id sắp theo display_order."""
        if not criteria_ids:
            return []
        stmt = (
            select(InspectionCriterion)
            .where(InspectionCriterion.criteria_id.in_(criteria_ids))
            .order_by(
                InspectionCriterion.display_order.asc(),
                InspectionCriterion.criteria_id.asc(),
            )
        )
        return list(session.scalars(stmt).all())
