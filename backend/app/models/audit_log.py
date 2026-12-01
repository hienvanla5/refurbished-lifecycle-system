from __future__ import annotations

from typing import TYPE_CHECKING, Any

from sqlalchemy import ForeignKey, String
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.models.common import CreatedAtCol, StrPK36

if TYPE_CHECKING:
    from app.models.user import User


class AuditLog(Base):
    """Bảng 14: Nhật ký thao tác đối soát trách nhiệm (audit_logs)."""

    __tablename__ = "audit_logs"

    log_id: Mapped[StrPK36]
    actor_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("users.user_id", ondelete="RESTRICT"),
        nullable=False,
    )
    action: Mapped[str] = mapped_column(String(50), nullable=False)
    entity_name: Mapped[str] = mapped_column(String(50), nullable=False)
    entity_id: Mapped[str] = mapped_column(String(36), nullable=False)
    payload_json: Mapped[dict[str, Any] | None] = mapped_column(JSONB, nullable=True)
    created_at: Mapped[CreatedAtCol]

    actor: Mapped[User] = relationship(
        back_populates="audit_logs",
        foreign_keys=[actor_id],
    )
