import math
from datetime import date, datetime, time, timedelta

from sqlalchemy.orm import Session

from app.core.exceptions import UnprocessableEntityError
from app.models.enums import UserRole
from app.repositories import AuditLogRepository
from app.schemas.audit_log import (
    AuditLogActorOptionPayload,
    AuditLogItemPayload,
    AuditLogListPayload,
)
from app.services.privacy import sanitize_audit_metadata


class AuditLogService:
    """Service nghiệp vụ tra cứu nhật ký đối soát trách nhiệm (audit_logs) sạch PII."""

    @staticmethod
    def list_audit_logs(
        session: Session,
        *,
        page: int = 1,
        page_size: int = 20,
        action: str | None = None,
        entity_name: str | None = None,
        actor_id: str | None = None,
        date_from: date | None = None,
        date_to: date | None = None,
        search: str | None = None,
    ) -> AuditLogListPayload:
        """Lọc, phân trang và làm sạch dữ liệu PII/bí mật trước khi trả nhật ký cho ADMIN."""
        if date_from is not None and date_to is not None and date_from > date_to:
            raise UnprocessableEntityError(
                "Ngày bắt đầu không được lớn hơn ngày kết thúc",
                errors=[
                    {
                        "field": "date_from",
                        "message": "date_from phải nhỏ hơn hoặc bằng date_to",
                        "type": "invalid_date_range",
                    }
                ],
            )

        start_dt = datetime.combine(date_from, time.min) if date_from is not None else None
        end_dt = (
            datetime.combine(date_to + timedelta(days=1), time.min)
            if date_to is not None
            else None
        )

        normalized_action = action.strip().upper() if action and action.strip() else None
        normalized_entity = (
            entity_name.strip().lower() if entity_name and entity_name.strip() else None
        )
        normalized_actor_id = actor_id.strip() if actor_id and actor_id.strip() else None
        normalized_search = search.strip() if search and search.strip() else None

        rows, total = AuditLogRepository.list_audit_logs(
            session,
            page=page,
            page_size=page_size,
            action=normalized_action,
            entity_name=normalized_entity,
            actor_id=normalized_actor_id,
            start_dt=start_dt,
            end_dt=end_dt,
            search=normalized_search,
        )

        items: list[AuditLogItemPayload] = []
        for row in rows:
            actor = row.actor
            items.append(
                AuditLogItemPayload(
                    log_id=row.log_id,
                    actor_id=row.actor_id,
                    actor_username=actor.username if actor is not None else "system",
                    actor_full_name=actor.full_name if actor is not None else "Hệ thống",
                    actor_role=UserRole(actor.role) if actor is not None else UserRole.ADMIN,
                    action=row.action,
                    entity_name=row.entity_name,
                    entity_id=row.entity_id,
                    payload_json=sanitize_audit_metadata(row.payload_json),
                    created_at=row.created_at,
                )
            )

        available_actions = AuditLogRepository.list_distinct_actions(session)
        available_entities = AuditLogRepository.list_distinct_entities(session)
        actor_options = [
            AuditLogActorOptionPayload(
                user_id=user.user_id,
                username=user.username,
                full_name=user.full_name,
                role=UserRole(user.role),
            )
            for user in AuditLogRepository.list_actor_options(session)
        ]

        total_pages = math.ceil(total / page_size) if total > 0 else 0
        return AuditLogListPayload(
            total=total,
            page=page,
            page_size=page_size,
            total_pages=total_pages,
            available_actions=available_actions,
            available_entities=available_entities,
            available_actors=actor_options,
            items=items,
        )
