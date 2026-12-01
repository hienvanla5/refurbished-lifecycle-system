from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import User


class UserRepository:
    """Repository truy vấn bảng users (chỉ chứa truy vấn SQLAlchemy thuần túy)."""

    @staticmethod
    def get_by_id(session: Session, user_id: str) -> User | None:
        return session.get(User, user_id)

    @staticmethod
    def get_by_username(session: Session, username: str) -> User | None:
        return session.scalar(select(User).where(User.username == username))
