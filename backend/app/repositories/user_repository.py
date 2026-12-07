from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import User, UserRole


class UserRepository:
    """Repository truy vấn bảng users (chỉ chứa truy vấn SQLAlchemy thuần túy)."""

    @staticmethod
    def get_by_id(session: Session, user_id: str) -> User | None:
        return session.get(User, user_id)

    @staticmethod
    def get_by_username(session: Session, username: str) -> User | None:
        return session.scalar(select(User).where(User.username == username))

    @staticmethod
    def list_active_by_role(session: Session, role: UserRole) -> list[User]:
        stmt = (
            select(User)
            .where(User.role == role.value, User.is_active.is_(True))
            .order_by(User.full_name.asc(), User.user_id.asc())
        )
        return list(session.scalars(stmt).all())
