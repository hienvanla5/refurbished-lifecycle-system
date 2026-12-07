from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, joinedload, selectinload

from app.models import (
    AuditLog,
    Customer,
    Device,
    DeviceImage,
    DeviceModel,
    DeviceStatus,
    ImageType,
    InspectionDetail,
    InspectionRecord,
    ReplacementHistory,
    SalesInvoice,
    WarrantyTicket,
)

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
    def get_device_for_update(session: Session, device_id: str) -> Device | None:
        """Khóa hàng thiết bị bằng SELECT ... FOR UPDATE để chuyển trạng thái nguyên tử."""
        stmt = (
            select(Device)
            .where(Device.device_id == device_id)
            .with_for_update(of=Device)
            .execution_options(populate_existing=True)
        )
        return session.scalar(stmt)

    @staticmethod
    def exists_by_qr_code(session: Session, qr_code: str) -> bool:
        """Kiểm tra token QR 64 ký tự đã tồn tại trên bảng devices hay chưa (BR-06)."""
        stmt = select(Device.device_id).where(Device.qr_code == qr_code).limit(1)
        return session.scalar(stmt) is not None

    @staticmethod
    def get_device_for_qr_label(session: Session, device_id: str) -> Device | None:
        """Tải thiết bị cùng dòng máy (không nạp PII khách hàng) để render tem QR chỉ đọc."""
        stmt = (
            select(Device)
            .options(joinedload(Device.device_model))
            .where(Device.device_id == device_id)
        )
        return session.scalars(stmt).unique().one_or_none()

    @staticmethod
    def get_latest_locked_inspection_for_device(
        session: Session,
        device_id: str,
        *,
        with_details: bool = False,
    ) -> InspectionRecord | None:
        """Lấy phiếu kiểm định đã khóa mới nhất tận dụng idx_inspections_device_locked."""
        stmt = select(InspectionRecord).where(
            InspectionRecord.device_id == device_id,
            InspectionRecord.is_locked.is_(True),
        )
        if with_details:
            stmt = stmt.options(
                selectinload(InspectionRecord.details).joinedload(InspectionDetail.criterion),
                selectinload(InspectionRecord.replacement_histories).joinedload(
                    ReplacementHistory.spare_part
                ),
            )
        stmt = stmt.order_by(
            InspectionRecord.locked_at.desc(),
            InspectionRecord.record_id.desc(),
        ).limit(1)
        return session.scalars(stmt).unique().one_or_none()

    @staticmethod
    def get_public_trace_device_by_qr_code(session: Session, qr_code: str) -> Device | None:
        """Tra cứu thiết bị công khai theo token QR (tuyệt đối không JOIN bảng customers/users)."""
        stmt = (
            select(Device)
            .options(
                joinedload(Device.device_model),
                selectinload(Device.images),
                joinedload(Device.sales_invoice),
                selectinload(Device.warranty_tickets),
            )
            .where(Device.qr_code == qr_code)
        )
        return session.scalars(stmt).unique().one_or_none()

    @staticmethod
    def get_latest_device_audit_log_by_action(
        session: Session,
        *,
        device_id: str,
        action: str,
    ) -> AuditLog | None:
        """Lấy bản ghi AuditLog mới nhất của một hành động trên thiết bị."""
        stmt = (
            select(AuditLog)
            .options(joinedload(AuditLog.actor))
            .where(
                AuditLog.entity_name == "devices",
                AuditLog.entity_id == device_id,
                AuditLog.action == action,
            )
            .order_by(AuditLog.created_at.desc(), AuditLog.log_id.desc())
            .limit(1)
        )
        return session.scalar(stmt)

    @staticmethod
    def get_model_by_id(session: Session, model_id: str) -> DeviceModel | None:
        return session.get(DeviceModel, model_id)

    @classmethod
    def list_device_models(
        cls,
        session: Session,
        *,
        device_type: str | None = None,
        search: str | None = None,
    ) -> list[DeviceModel]:
        """Lấy danh mục dòng máy sắp xếp theo hãng, tên máy và dung lượng."""
        stmt = select(DeviceModel)
        if device_type is not None:
            stmt = stmt.where(DeviceModel.device_type == device_type)
        if search is not None and search.strip():
            escaped = cls._escape_like_keyword(search.strip())
            pattern = f"%{escaped}%"
            stmt = stmt.where(
                or_(
                    DeviceModel.brand.ilike(pattern, escape="\\"),
                    DeviceModel.model_name.ilike(pattern, escape="\\"),
                    DeviceModel.storage_capacity.ilike(pattern, escape="\\"),
                )
            )
        stmt = stmt.order_by(
            DeviceModel.brand.asc(),
            DeviceModel.model_name.asc(),
            DeviceModel.storage_capacity.asc(),
            DeviceModel.model_id.asc(),
        )
        return list(session.scalars(stmt).all())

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
    def _ready_for_inspection_device_ids_subquery():
        """Subquery trả các device_id đã có đủ 4 ảnh góc BM-01 (TR-01)."""
        return (
            select(DeviceImage.device_id)
            .where(DeviceImage.image_type.in_(REQUIRED_CORNER_IMAGE_TYPES))
            .group_by(DeviceImage.device_id)
            .having(
                func.count(func.distinct(DeviceImage.image_type))
                == len(REQUIRED_CORNER_IMAGE_TYPES)
            )
        )

    @staticmethod
    def _escape_like_keyword(keyword: str) -> str:
        return keyword.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")

    @classmethod
    def list_inspection_queue_devices(cls, session: Session) -> list[Device]:
        """Truy vấn hàng đợi PENDING_INSPECTION đã qua cổng kiểm tra đủ 4 ảnh góc (TR-01)."""
        stmt = (
            select(Device)
            .where(
                Device.status == DeviceStatus.PENDING_INSPECTION.value,
                Device.device_id.in_(cls._ready_for_inspection_device_ids_subquery()),
            )
            .order_by(Device.created_at.asc(), Device.device_id.asc())
        )
        return list(session.scalars(stmt).all())

    @classmethod
    def list_devices(
        cls,
        session: Session,
        *,
        status: DeviceStatus | None = None,
        search: str | None = None,
        ready_for_inspection_queue: bool = False,
        page: int = 1,
        page_size: int = 20,
    ) -> tuple[list[Device], int]:
        """Truy vấn danh sách thiết bị phân trang, lọc 9 trạng thái và tìm IMEI/Serial."""
        conditions = []
        if status is not None:
            conditions.append(Device.status == status.value)
        if ready_for_inspection_queue:
            conditions.append(Device.status == DeviceStatus.PENDING_INSPECTION.value)
            conditions.append(Device.device_id.in_(cls._ready_for_inspection_device_ids_subquery()))
        if search:
            cleaned = search.strip()
            if cleaned:
                pattern = f"%{cls._escape_like_keyword(cleaned)}%"
                conditions.append(
                    or_(
                        Device.imei_1.ilike(pattern, escape="\\"),
                        Device.imei_2.ilike(pattern, escape="\\"),
                        Device.serial_number.ilike(pattern, escape="\\"),
                        Device.receipt_code.ilike(pattern, escape="\\"),
                    )
                )

        count_stmt = select(func.count()).select_from(Device).where(*conditions)
        total = int(session.scalar(count_stmt) or 0)
        if total == 0:
            return [], 0

        stmt = (
            select(Device)
            .options(
                joinedload(Device.device_model),
                joinedload(Device.seller),
                selectinload(Device.images),
                selectinload(Device.inspection_records),
            )
            .where(*conditions)
            .order_by(Device.created_at.desc(), Device.device_id.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
        devices = list(session.scalars(stmt).unique().all())
        return devices, total

    @staticmethod
    def get_device_with_lifecycle(session: Session, device_id: str) -> Device | None:
        """Tải đầy đủ hồ sơ thiết bị cùng các bảng vòng đời phục vụ màn chi tiết."""
        stmt = (
            select(Device)
            .options(
                joinedload(Device.device_model),
                joinedload(Device.seller),
                joinedload(Device.receiver),
                selectinload(Device.images),
                selectinload(Device.inspection_records).joinedload(InspectionRecord.technician),
                selectinload(Device.inspection_records).joinedload(InspectionRecord.approver),
                selectinload(Device.replacement_histories).joinedload(
                    ReplacementHistory.spare_part
                ),
                selectinload(Device.replacement_histories).joinedload(
                    ReplacementHistory.approver
                ),
                selectinload(Device.replacement_histories).joinedload(
                    ReplacementHistory.replacer
                ),
                joinedload(Device.sales_invoice).joinedload(SalesInvoice.buyer),
                joinedload(Device.sales_invoice).joinedload(SalesInvoice.salesperson),
                selectinload(Device.warranty_tickets).joinedload(WarrantyTicket.receiver),
                selectinload(Device.warranty_tickets).joinedload(WarrantyTicket.technician),
            )
            .where(Device.device_id == device_id)
        )
        return session.scalars(stmt).unique().one_or_none()

    @staticmethod
    def list_device_audit_logs(session: Session, *, device: Device) -> list[AuditLog]:
        """Lấy toàn bộ AuditLog gắn với thiết bị hoặc các bản ghi con thuộc vòng đời của nó."""
        match_clauses = [
            (AuditLog.entity_name == "devices") & (AuditLog.entity_id == device.device_id),
            AuditLog.payload_json["device_id"].as_string() == device.device_id,
        ]
        image_ids = [img.image_id for img in device.images]
        if image_ids:
            match_clauses.append(
                (AuditLog.entity_name == "device_images") & (AuditLog.entity_id.in_(image_ids))
            )
        record_ids = [rec.record_id for rec in device.inspection_records]
        if record_ids:
            match_clauses.append(
                (AuditLog.entity_name == "inspection_records")
                & (AuditLog.entity_id.in_(record_ids))
            )
        replacement_ids = [rep.replacement_id for rep in device.replacement_histories]
        if replacement_ids:
            match_clauses.append(
                (AuditLog.entity_name == "replacement_history")
                & (AuditLog.entity_id.in_(replacement_ids))
            )
        if device.sales_invoice is not None:
            match_clauses.append(
                (AuditLog.entity_name == "sales_invoices")
                & (AuditLog.entity_id == device.sales_invoice.invoice_id)
            )
        ticket_ids = [ticket.ticket_id for ticket in device.warranty_tickets]
        if ticket_ids:
            match_clauses.append(
                (AuditLog.entity_name == "warranty_tickets")
                & (AuditLog.entity_id.in_(ticket_ids))
            )

        stmt = (
            select(AuditLog)
            .options(joinedload(AuditLog.actor))
            .where(or_(*match_clauses))
            .order_by(AuditLog.created_at.asc(), AuditLog.log_id.asc())
        )
        return list(session.scalars(stmt).all())
