from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.models import AuditLog, User, UserRole


def _escape_like_pattern(keyword: str) -> str:
    escaped = keyword.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    return f"%{escaped}%"


class UserRepository:
    """Repository truy vấn bảng users (chỉ chứa truy vấn SQLAlchemy thuần túy)."""

    @staticmethod
    def get_by_id(session: Session, user_id: str) -> User | None:
        return session.get(User, user_id)

    @staticmethod
    def get_by_id_for_update(session: Session, user_id: str) -> User | None:
        stmt = (
            select(User)
            .where(User.user_id == user_id)
            .with_for_update()
            .execution_options(populate_existing=True)
        )
        return session.scalar(stmt)

    @staticmethod
    def get_by_username(session: Session, username: str) -> User | None:
        return session.scalar(select(User).where(User.username == username))

    @staticmethod
    def get_by_username_case_insensitive(
        session: Session,
        username: str,
        *,
        exclude_user_id: str | None = None,
    ) -> User | None:
        stmt = select(User).where(func.lower(User.username) == username.lower())
        if exclude_user_id is not None:
            stmt = stmt.where(User.user_id != exclude_user_id)
        return session.scalar(stmt)

    @staticmethod
    def count_active_admins(session: Session) -> int:
        stmt = select(func.count(User.user_id)).where(
            User.role == UserRole.ADMIN.value,
            User.is_active.is_(True),
        )
        return int(session.scalar(stmt) or 0)

    @staticmethod
    def list_active_by_role(session: Session, role: UserRole) -> list[User]:
        stmt = (
            select(User)
            .where(User.role == role.value, User.is_active.is_(True))
            .order_by(User.full_name.asc(), User.user_id.asc())
        )
        return list(session.scalars(stmt).all())

    @staticmethod
    def list_users(
        session: Session,
        *,
        role: UserRole | None = None,
        is_active: bool | None = None,
        search: str | None = None,
        page: int = 1,
        page_size: int = 20,
    ) -> tuple[list[User], int]:
        stmt = select(User)
        count_stmt = select(func.count(User.user_id))

        if role is not None:
            stmt = stmt.where(User.role == role.value)
            count_stmt = count_stmt.where(User.role == role.value)

        if is_active is not None:
            stmt = stmt.where(User.is_active.is_(is_active))
            count_stmt = count_stmt.where(User.is_active.is_(is_active))

        cleaned_search = (search or "").strip()
        if cleaned_search:
            like_pattern = _escape_like_pattern(cleaned_search)
            search_clause = or_(
                User.username.ilike(like_pattern, escape="\\"),
                User.full_name.ilike(like_pattern, escape="\\"),
            )
            stmt = stmt.where(search_clause)
            count_stmt = count_stmt.where(search_clause)

        total = int(session.scalar(count_stmt) or 0)
        offset = (page - 1) * page_size
        stmt = (
            stmt.order_by(User.is_active.desc(), User.created_at.desc(), User.user_id.asc())
            .offset(offset)
            .limit(page_size)
        )
        return list(session.scalars(stmt).all()), total

    @staticmethod
    def get_summary_counts(session: Session) -> tuple[int, int, int, dict[str, int]]:
        """Thống kê tổng số nhân sự đang hoạt động, đã khóa và phân bổ theo vai trò."""
        rows = session.execute(
            select(User.role, User.is_active, func.count(User.user_id)).group_by(
                User.role,
                User.is_active,
            )
        ).all()

        active_count = 0
        inactive_count = 0
        role_counts: dict[str, int] = {role.value: 0 for role in UserRole}

        for role_value, active_flag, count_value in rows:
            qty = int(count_value or 0)
            if active_flag:
                active_count += qty
            else:
                inactive_count += qty
            if role_value in role_counts:
                role_counts[role_value] += qty

        all_total = active_count + inactive_count
        return all_total, active_count, inactive_count, role_counts

    @staticmethod
    def add_user(session: Session, user: User) -> User:
        session.add(user)
        return user

    @staticmethod
    def add_audit_log(session: Session, audit_log: AuditLog) -> AuditLog:
        session.add(audit_log)
        return audit_log
