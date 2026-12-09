"""Package chứa tầng Repository truy vấn SQLAlchemy tới CSDL."""

from app.repositories.audit_log_repository import AuditLogRepository
from app.repositories.criteria_repository import CriteriaRepository
from app.repositories.dashboard_repository import DashboardRepository
from app.repositories.device_repository import DeviceRepository
from app.repositories.inspection_repository import InspectionRepository
from app.repositories.notification_repository import NotificationRepository
from app.repositories.part_repository import PartRepository
from app.repositories.sales_repository import SalesRepository
from app.repositories.user_repository import UserRepository
from app.repositories.warranty_repository import WarrantyRepository

__all__ = [
    "AuditLogRepository",
    "CriteriaRepository",
    "DashboardRepository",
    "DeviceRepository",
    "InspectionRepository",
    "NotificationRepository",
    "PartRepository",
    "SalesRepository",
    "UserRepository",
    "WarrantyRepository",
]
