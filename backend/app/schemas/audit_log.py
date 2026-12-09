from datetime import datetime
from typing import Any

from pydantic import BaseModel

from app.models.enums import UserRole


class AuditLogActorOptionPayload(BaseModel):
    """Tùy chọn nhân sự để lọc danh sách nhật ký thao tác hệ thống."""

    user_id: str
    username: str
    full_name: str
    role: UserRole


class AuditLogItemPayload(BaseModel):
    """Một bản ghi nhật ký đối soát trách nhiệm đã được lọc sạch PII và bí mật."""

    log_id: str
    actor_id: str
    actor_username: str
    actor_full_name: str
    actor_role: UserRole
    action: str
    entity_name: str
    entity_id: str
    payload_json: dict[str, Any] | None = None
    created_at: datetime


class AuditLogListPayload(BaseModel):
    """Danh sách nhật ký hệ thống phân trang kèm các giá trị bộ lọc khả dụng."""

    total: int
    page: int
    page_size: int
    total_pages: int
    available_actions: list[str]
    available_entities: list[str]
    available_actors: list[AuditLogActorOptionPayload]
    items: list[AuditLogItemPayload]
