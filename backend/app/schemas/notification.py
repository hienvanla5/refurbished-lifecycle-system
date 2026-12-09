from datetime import datetime
from enum import StrEnum

from pydantic import BaseModel, Field, model_validator


class NotificationType(StrEnum):
    """Nhóm sự kiện thông báo nội bộ tổng hợp thời gian thực trên 14 bảng 3NF."""

    INSPECTION_REJECTED = "INSPECTION_REJECTED"
    WARRANTY_NEW = "WARRANTY_NEW"
    PART_LOW_STOCK = "PART_LOW_STOCK"


class NotificationSeverity(StrEnum):
    """Mức độ ưu tiên hiển thị trực quan cho từng thông báo."""

    CRITICAL = "CRITICAL"
    WARNING = "WARNING"
    INFO = "INFO"


class NotificationItemPayload(BaseModel):
    """Một mục thông báo nội bộ sạch PII phục vụ Chuông thông báo và kiểm soát tiến độ."""

    notification_id: str
    notification_type: NotificationType
    severity: NotificationSeverity
    title: str
    message: str
    reference_id: str
    reference_code: str
    target_url: str
    is_read: bool
    read_at: datetime | None = None
    created_at: datetime


class NotificationListPayload(BaseModel):
    """Danh sách thông báo nội bộ của nhân sự hiện hành kèm tổng số chưa đọc."""

    unread_count: int
    total: int
    by_type_counts: dict[str, int]
    items: list[NotificationItemPayload]


class NotificationReadRequest(BaseModel):
    """Payload đánh dấu đã đọc một thông báo cụ thể hoặc toàn bộ thông báo đang hiện hành."""

    notification_id: str | None = Field(
        default=None,
        max_length=80,
        description="Mã thông báo cần đánh dấu đã đọc (bỏ trống khi mark_all=true)",
    )
    mark_all: bool = Field(
        default=False,
        description="Đặt true để đánh dấu đã đọc toàn bộ thông báo chưa đọc của người dùng",
    )

    @model_validator(mode="after")
    def validate_read_target(self) -> "NotificationReadRequest":
        if self.notification_id is not None:
            cleaned = self.notification_id.strip()
            self.notification_id = cleaned if cleaned else None

        if not self.mark_all and self.notification_id is None:
            raise ValueError("Phải cung cấp notification_id hoặc đặt mark_all=true")
        if self.mark_all and self.notification_id is not None:
            raise ValueError("Chỉ chọn một trong hai: notification_id hoặc mark_all=true")
        return self


class NotificationReadResultPayload(BaseModel):
    """Kết quả cập nhật trạng thái đã đọc thông báo cho người dùng hiện hành."""

    marked_count: int
    unread_count: int
    marked_notification_id: str | None = None
    mark_all: bool = False
