from datetime import UTC, datetime

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.exceptions import ConflictError, NotFoundError
from app.models import (
    AuditLog,
    Customer,
    CustomerType,
    Device,
    DeviceModel,
    DeviceStatus,
    ImageType,
    User,
)
from app.models.common import generate_uuid_str
from app.repositories import DeviceRepository
from app.schemas.device import (
    DeviceModelSummaryPayload,
    DeviceReceivePayload,
    DeviceReceiveRequest,
    MaskedSellerPayload,
)

REQUIRED_FOUR_ANGLE_IMAGES: tuple[ImageType, ...] = (
    ImageType.FRONT,
    ImageType.BACK,
    ImageType.LEFT_EDGE,
    ImageType.RIGHT_EDGE,
)

_MAX_RECEIPT_RETRIES = 5


def mask_sensitive_tail(value: str | None, keep_last: int = 4) -> str | None:
    """Che ký tự nhạy cảm đầu chuỗi và giữ lại `keep_last` ký tự cuối (BR-06, NFR-03)."""
    if value is None:
        return None
    if len(value) <= keep_last:
        return "*" * len(value)
    return ("*" * (len(value) - keep_last)) + value[-keep_last:]


class DeviceService:
    """Xử lý nghiệp vụ tiếp nhận thiết bị BM-01, kiểm tra BR-01 và sinh mã phiếu REC."""

    @staticmethod
    def _ensure_model_exists(session: Session, model_id: str) -> DeviceModel:
        device_model = DeviceRepository.get_model_by_id(session, model_id)
        if device_model is None:
            raise NotFoundError(
                f"Không tìm thấy dòng máy '{model_id}' trong danh mục thiết bị",
                errors=[
                    {
                        "field": "model_id",
                        "message": "Dòng máy tham chiếu không tồn tại",
                        "type": "model_not_found",
                    }
                ],
            )
        return device_model

    @staticmethod
    def _ensure_imeis_available(
        session: Session,
        imei_1: str,
        imei_2: str | None,
    ) -> None:
        """Kiểm tra BR-01: chặn IMEI đang xử lý, cho phép thu mua lại máy SOLD/RETURNED."""
        for field_name, imei_value in (("imei_1", imei_1), ("imei_2", imei_2)):
            if imei_value is None:
                continue
            active_device = DeviceRepository.find_active_by_imei(session, imei_value)
            if active_device is not None:
                raise ConflictError(
                    f"IMEI {imei_value} hiện đang trong quy trình xử lý "
                    f"(phiếu {active_device.receipt_code}, trạng thái {active_device.status})",
                    errors=[
                        {
                            "field": field_name,
                            "message": (
                                f"Hồ sơ thiết bị {active_device.receipt_code} mang IMEI này "
                                "chưa hoàn tất vòng đời nên không thể tiếp nhận trùng (BR-01)"
                            ),
                            "type": "imei_active_conflict",
                        }
                    ],
                )

    @staticmethod
    def _build_next_receipt_code(session: Session, now_utc: datetime, offset: int = 0) -> str:
        """Sinh mã phiếu tiếp nhận chuẩn REC-YYYYMMDD-XXXX tăng dần trong ngày."""
        prefix = f"REC-{now_utc.strftime('%Y%m%d')}-"
        latest_code = DeviceRepository.get_latest_receipt_code_by_prefix(session, prefix)
        next_sequence = 1
        if latest_code is not None and latest_code.startswith(prefix):
            suffix = latest_code[len(prefix) :]
            if suffix.isdigit():
                next_sequence = int(suffix) + 1
        next_sequence += offset
        return f"{prefix}{next_sequence:04d}"

    @staticmethod
    def _extract_pg_constraint_name(exc: IntegrityError) -> str:
        orig = exc.orig
        diag = getattr(orig, "diag", None)
        constraint_name = getattr(diag, "constraint_name", None)
        return str(constraint_name or "")

    @classmethod
    def _build_conflict_from_integrity_error(
        cls,
        exc: IntegrityError,
        imei_1: str,
        imei_2: str | None,
    ) -> ConflictError | None:
        constraint_name = cls._extract_pg_constraint_name(exc).lower()
        error_text = str(exc.orig or exc).lower()
        combined = f"{constraint_name} {error_text}"
        if "uq_devices_active_imei2" in combined:
            return ConflictError(
                f"IMEI {imei_2} hiện đang trong quy trình xử lý trong hệ thống",
                errors=[
                    {
                        "field": "imei_2",
                        "message": "IMEI 2 đang gắn với hồ sơ chưa hoàn tất vòng đời (BR-01)",
                        "type": "imei_active_conflict",
                    }
                ],
            )
        if "uq_devices_active_imei1" in combined:
            return ConflictError(
                f"IMEI {imei_1} hiện đang trong quy trình xử lý trong hệ thống",
                errors=[
                    {
                        "field": "imei_1",
                        "message": "IMEI 1 đang gắn với hồ sơ chưa hoàn tất vòng đời (BR-01)",
                        "type": "imei_active_conflict",
                    }
                ],
            )
        return None

    @staticmethod
    def _prepare_seller(
        session: Session,
        payload: DeviceReceiveRequest,
    ) -> tuple[Customer, bool]:
        if payload.seller_id is not None:
            existing = DeviceRepository.get_customer_by_id(session, payload.seller_id)
            if existing is None:
                raise NotFoundError(
                    f"Không tìm thấy khách hàng người bán '{payload.seller_id}'",
                    errors=[
                        {
                            "field": "seller_id",
                            "message": "Khách hàng tham chiếu không tồn tại",
                            "type": "seller_not_found",
                        }
                    ],
                )
            if existing.customer_type == CustomerType.BUYER.value:
                existing.customer_type = CustomerType.BOTH.value
            return existing, False

        assert payload.seller is not None
        new_seller = Customer(
            customer_id=generate_uuid_str(),
            full_name=payload.seller.full_name,
            phone_number=payload.seller.phone_number,
            cccd_number=payload.seller.cccd_number,
            customer_type=CustomerType.SELLER.value,
            address=payload.seller.address,
        )
        return new_seller, True

    @classmethod
    def receive_device(
        cls,
        session: Session,
        payload: DeviceReceiveRequest,
        actor: User,
    ) -> DeviceReceivePayload:
        """Khởi tạo hồ sơ thiết bị cũ BM-01, sinh mã REC-YYYYMMDD-XXXX và ghi AuditLog."""
        device_model = cls._ensure_model_exists(session, payload.model_id)
        cls._ensure_imeis_available(session, payload.imei_1, payload.imei_2)

        seller, is_new_seller = cls._prepare_seller(session, payload)
        now_utc = datetime.now(UTC)

        created_device: Device | None = None
        for attempt in range(_MAX_RECEIPT_RETRIES):
            receipt_code = cls._build_next_receipt_code(session, now_utc, offset=attempt)
            device_id = generate_uuid_str()
            device = Device(
                device_id=device_id,
                receipt_code=receipt_code,
                model_id=device_model.model_id,
                seller_id=seller.customer_id,
                received_by=actor.user_id,
                imei_1=payload.imei_1,
                imei_2=payload.imei_2,
                serial_number=payload.serial_number,
                color=payload.color,
                accessories_note=payload.accessories_note,
                initial_condition_note=payload.initial_condition_note,
                specs_json=payload.specs_json,
                status=DeviceStatus.PENDING_INSPECTION.value,
            )
            audit_log = AuditLog(
                log_id=generate_uuid_str(),
                actor_id=actor.user_id,
                action="DEVICE_RECEIVE",
                entity_name="devices",
                entity_id=device_id,
                payload_json={
                    "receipt_code": receipt_code,
                    "model_id": device_model.model_id,
                    "seller_id": seller.customer_id,
                    "imei_1": payload.imei_1,
                    "imei_2": payload.imei_2,
                    "serial_number": payload.serial_number,
                    "status": DeviceStatus.PENDING_INSPECTION.value,
                },
            )

            try:
                with session.begin_nested():
                    if is_new_seller:
                        DeviceRepository.add_customer(session, seller)
                        session.flush()
                    DeviceRepository.add_device(session, device)
                    DeviceRepository.add_audit_log(session, audit_log)
                    session.flush()
                created_device = device
                break
            except IntegrityError as exc:
                conflict = cls._build_conflict_from_integrity_error(
                    exc,
                    imei_1=payload.imei_1,
                    imei_2=payload.imei_2,
                )
                if conflict is not None:
                    session.rollback()
                    raise conflict from exc

                constraint_name = cls._extract_pg_constraint_name(exc).lower()
                error_text = str(exc.orig or exc).lower()
                is_receipt_collision = (
                    "receipt_code" in constraint_name or "receipt_code" in error_text
                )
                if is_receipt_collision and attempt < _MAX_RECEIPT_RETRIES - 1:
                    continue

                session.rollback()
                raise

        if created_device is None:
            session.rollback()
            raise ConflictError("Không thể cấp phát mã phiếu tiếp nhận duy nhất, vui lòng thử lại")

        session.commit()
        session.refresh(created_device)
        session.refresh(seller)

        return DeviceReceivePayload(
            device_id=created_device.device_id,
            receipt_code=created_device.receipt_code,
            model_id=created_device.model_id,
            seller_id=created_device.seller_id,
            received_by=created_device.received_by,
            imei_1=created_device.imei_1,
            imei_2=created_device.imei_2,
            serial_number=created_device.serial_number,
            color=created_device.color,
            accessories_note=created_device.accessories_note,
            initial_condition_note=created_device.initial_condition_note,
            specs_json=created_device.specs_json,
            status=DeviceStatus(created_device.status),
            has_required_images=False,
            missing_image_types=list(REQUIRED_FOUR_ANGLE_IMAGES),
            created_at=created_device.created_at,
            device_model=DeviceModelSummaryPayload.model_validate(device_model),
            seller=MaskedSellerPayload(
                customer_id=seller.customer_id,
                full_name=seller.full_name,
                customer_type=CustomerType(seller.customer_type),
                masked_phone_number=mask_sensitive_tail(seller.phone_number) or "****",
                masked_cccd_number=mask_sensitive_tail(seller.cccd_number),
            ),
        )
