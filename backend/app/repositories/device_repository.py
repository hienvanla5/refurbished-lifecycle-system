from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.models import AuditLog, Customer, Device, DeviceModel, DeviceStatus

ACTIVE_IMEI_EXCLUDED_STATUSES: tuple[str, ...] = (
    DeviceStatus.RETURNED_TO_SELLER.value,
    DeviceStatus.SOLD.value,
)


class DeviceRepository:
    """Repository SQLAlchemy cho thiết bị, dòng máy và khách hàng."""

    @staticmethod
    def get_model_by_id(session: Session, model_id: str) -> DeviceModel | None:
        return session.get(DeviceModel, model_id)

    @staticmethod
    def get_customer_by_id(session: Session, customer_id: str) -> Customer | None:
        return session.get(Customer, customer_id)

    @staticmethod
    def find_active_by_imei(session: Session, imei: str) -> Device | None:
        """Tìm thiết bị đang nằm trong quy trình xử lý có imei_1 hoặc imei_2 trùng (BR-01)."""
        stmt = (
            select(Device)
            .where(
                Device.status.not_in(ACTIVE_IMEI_EXCLUDED_STATUSES),
                or_(Device.imei_1 == imei, Device.imei_2 == imei),
            )
            .limit(1)
        )
        return session.scalar(stmt)

    @staticmethod
    def get_latest_receipt_code_by_prefix(session: Session, prefix: str) -> str | None:
        """Lấy mã phiếu tiếp nhận lớn nhất trong ngày theo tiền tố REC-YYYYMMDD-."""
        stmt = (
            select(Device.receipt_code)
            .where(Device.receipt_code.like(f"{prefix}%"))
            .order_by(Device.receipt_code.desc())
            .limit(1)
        )
        return session.scalar(stmt)

    @staticmethod
    def add_customer(session: Session, customer: Customer) -> Customer:
        session.add(customer)
        return customer

    @staticmethod
    def add_device(session: Session, device: Device) -> Device:
        session.add(device)
        return device

    @staticmethod
    def add_audit_log(session: Session, audit_log: AuditLog) -> AuditLog:
        session.add(audit_log)
        return audit_log
