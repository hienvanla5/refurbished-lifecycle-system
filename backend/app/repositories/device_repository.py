from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.models import AuditLog, Customer, Device, DeviceImage, DeviceModel, DeviceStatus, ImageType

ACTIVE_IMEI_EXCLUDED_STATUSES: tuple[str, ...] = (
    DeviceStatus.RETURNED_TO_SELLER.value,
    DeviceStatus.SOLD.value,
)

REQUIRED_CORNER_IMAGE_TYPES: tuple[str, ...] = (
    ImageType.FRONT.value,
    ImageType.BACK.value,
    ImageType.LEFT_EDGE.value,
    ImageType.RIGHT_EDGE.value,
)


class DeviceRepository:
    """Repository SQLAlchemy cho thiết bị, ảnh, dòng máy và khách hàng."""

    @staticmethod
    def get_device_by_id(session: Session, device_id: str) -> Device | None:
        return session.get(Device, device_id)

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

    @staticmethod
    def add_device_image(session: Session, device_image: DeviceImage) -> DeviceImage:
        session.add(device_image)
        return device_image

    @staticmethod
    def get_uploaded_required_angle_types(session: Session, device_id: str) -> set[str]:
        """Lấy tập loại ảnh góc BM-01 (FRONT/BACK/LEFT_EDGE/RIGHT_EDGE) đã có của máy."""
        stmt = (
            select(DeviceImage.image_type)
            .where(
                DeviceImage.device_id == device_id,
                DeviceImage.image_type.in_(REQUIRED_CORNER_IMAGE_TYPES),
            )
            .distinct()
        )
        return set(session.scalars(stmt).all())

    @staticmethod
    def count_device_images(session: Session, device_id: str) -> int:
        stmt = (
            select(func.count())
            .select_from(DeviceImage)
            .where(DeviceImage.device_id == device_id)
        )
        return int(session.scalar(stmt) or 0)

    @staticmethod
    def list_inspection_queue_devices(session: Session) -> list[Device]:
        """Truy vấn hàng đợi PENDING_INSPECTION đã qua cổng kiểm tra đủ 4 ảnh góc (TR-01)."""
        ready_device_ids = (
            select(DeviceImage.device_id)
            .where(DeviceImage.image_type.in_(REQUIRED_CORNER_IMAGE_TYPES))
            .group_by(DeviceImage.device_id)
            .having(
                func.count(func.distinct(DeviceImage.image_type))
                == len(REQUIRED_CORNER_IMAGE_TYPES)
            )
        )
        stmt = (
            select(Device)
            .where(
                Device.status == DeviceStatus.PENDING_INSPECTION.value,
                Device.device_id.in_(ready_device_ids),
            )
            .order_by(Device.created_at.asc(), Device.device_id.asc())
        )
        return list(session.scalars(stmt).all())
