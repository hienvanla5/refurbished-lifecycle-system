from datetime import datetime

from sqlalchemy import Text, cast, func, or_, select
from sqlalchemy.orm import Session, joinedload

from app.models import AuditLog, User


class AuditLogRepository:
    """Repository SQLAlchemy truy vấn phân trang & lọc bảng nhật ký đối soát audit_logs."""

    @staticmethod
    def _escape_like(keyword: str) -> str:
        return keyword.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")

    @classmethod
    def list_audit_logs(
        cls,
        session: Session,
        *,
        page: int = 1,
        page_size: int = 20,
        action: str | None = None,
        entity_name: str | None = None,
        actor_id: str | None = None,
        start_dt: datetime | None = None,
        end_dt: datetime | None = None,
        search: str | None = None,
    ) -> tuple[list[AuditLog], int]:
        """Lấy danh sách nhật ký thao tác kèm thông tin người thực hiện, mới nhất trước."""
        filters = []
        if action:
            filters.append(AuditLog.action == action)
        if entity_name:
            filters.append(AuditLog.entity_name == entity_name)
        if actor_id:
            filters.append(AuditLog.actor_id == actor_id)
        if start_dt is not None:
            filters.append(AuditLog.created_at >= start_dt)
        if end_dt is not None:
            filters.append(AuditLog.created_at < end_dt)

        need_user_join = False
        if search and search.strip():
            escaped = cls._escape_like(search.strip())
            pattern = f"%{escaped}%"
            need_user_join = True
            filters.append(
                or_(
                    AuditLog.action.ilike(pattern, escape="\\"),
                    AuditLog.entity_name.ilike(pattern, escape="\\"),
                    AuditLog.entity_id.ilike(pattern, escape="\\"),
                    cast(AuditLog.payload_json, Text).ilike(pattern, escape="\\"),
                    User.full_name.ilike(pattern, escape="\\"),
                    User.username.ilike(pattern, escape="\\"),
                )
            )

        count_stmt = select(func.count(AuditLog.log_id))
        if need_user_join:
            count_stmt = count_stmt.join(User, User.user_id == AuditLog.actor_id)
        if filters:
            count_stmt = count_stmt.where(*filters)
        total = int(session.scalar(count_stmt) or 0)

        stmt = select(AuditLog).options(joinedload(AuditLog.actor))
        if need_user_join:
            stmt = stmt.join(User, User.user_id == AuditLog.actor_id)
        if filters:
            stmt = stmt.where(*filters)
        stmt = (
            stmt.order_by(AuditLog.created_at.desc(), AuditLog.log_id.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
        rows = list(session.scalars(stmt).unique().all())
        return rows, total

    @staticmethod
    def list_distinct_actions(session: Session) -> list[str]:
        stmt = select(AuditLog.action).distinct().order_by(AuditLog.action.asc())
        return [str(value) for value in session.scalars(stmt).all() if value]

    @staticmethod
    def list_distinct_entities(session: Session) -> list[str]:
        stmt = select(AuditLog.entity_name).distinct().order_by(AuditLog.entity_name.asc())
        return [str(value) for value in session.scalars(stmt).all() if value]

    @staticmethod
    def list_actor_options(session: Session) -> list[User]:
        stmt = select(User).order_by(User.full_name.asc(), User.username.asc())
        return list(session.scalars(stmt).all())
