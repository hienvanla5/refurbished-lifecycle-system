"""Package chứa toàn bộ 14 SQLAlchemy ORM models và StrEnum bám sát 02-database-schema.sql."""

from app.models.audit_log import AuditLog
from app.models.customer import Customer
from app.models.device import Device, DeviceImage, DeviceModel
from app.models.enums import (
    CustomerType,
    DeviceStatus,
    DeviceType,
    ImageType,
    InspectionResultStatus,
    OverallGrade,
    PaymentMethod,
    UserRole,
    WarrantyTicketStatus,
)
from app.models.inspection import (
    InspectionCriterion,
    InspectionDetail,
    InspectionRecord,
    ReplacementHistory,
)
from app.models.sales_warranty import SalesInvoice, WarrantyTicket
from app.models.spare_part import PartCompatibility, SparePart
from app.models.user import User

ALL_MODELS = (
    User,
    Customer,
    DeviceModel,
    Device,
    DeviceImage,
    InspectionCriterion,
    InspectionRecord,
    InspectionDetail,
    SparePart,
    PartCompatibility,
    ReplacementHistory,
    SalesInvoice,
    WarrantyTicket,
    AuditLog,
)

__all__ = [
    "ALL_MODELS",
    "AuditLog",
    "Customer",
    "CustomerType",
    "Device",
    "DeviceImage",
    "DeviceModel",
    "DeviceStatus",
    "DeviceType",
    "ImageType",
    "InspectionCriterion",
    "InspectionDetail",
    "InspectionRecord",
    "InspectionResultStatus",
    "OverallGrade",
    "PartCompatibility",
    "PaymentMethod",
    "ReplacementHistory",
    "SalesInvoice",
    "SparePart",
    "User",
    "UserRole",
    "WarrantyTicket",
    "WarrantyTicketStatus",
]
