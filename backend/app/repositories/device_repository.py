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
    def get_device_with_model(session: Session, device_id: str) -> Device | None:
        """Tải thiết bị cùng dòng máy (không JOIN khách hàng để giữ 0 PII)."""
        stmt = (
            select(Device)
            .options(joinedload(Device.device_model))
            .where(Device.device_id == device_id)
        )
        return session.scalars(stmt).unique().one_or_none()

    @staticmethod
    def get_device_for_qr_label(session: Session, device_id: str) -> Device | None:
        """Tải thiết bị cùng dòng máy (không nạp PII khách hàng) để render tem QR chỉ đọc."""
        return DeviceRepository.get_device_with_model(session, device_id)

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

    @staticmethod
    def get_model_for_update(session: Session, model_id: str) -> DeviceModel | None:
        """Khóa hàng dòng máy bằng SELECT ... FOR UPDATE trước khi cập nhật."""
        stmt = (
            select(DeviceModel)
            .where(DeviceModel.model_id == model_id)
            .with_for_update(of=DeviceModel)
            .execution_options(populate_existing=True)
        )
        return session.scalar(stmt)

    @staticmethod
    def find_model_by_signature(
        session: Session,
        *,
        brand: str,
        model_name: str,
        storage_capacity: str,
        exclude_model_id: str | None = None,
    ) -> DeviceModel | None:
        """Kiểm tra trùng (brand, model_name, storage_capacity) không phân biệt hoa thường."""
        stmt = select(DeviceModel).where(
            func.lower(DeviceModel.brand) == brand.strip().lower(),
            func.lower(DeviceModel.model_name) == model_name.strip().lower(),
            func.lower(DeviceModel.storage_capacity) == storage_capacity.strip().lower(),
        )
        if exclude_model_id is not None:
            stmt = stmt.where(DeviceModel.model_id != exclude_model_id)
        return session.scalar(stmt.limit(1))

    @staticmethod
    def add_device_model(session: Session, device_model: DeviceModel) -> DeviceModel:
        session.add(device_model)
        return device_model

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
        statuses: list[DeviceStatus] | None = None,
        search: str | None = None,
        ready_for_inspection_queue: bool = False,
        sort_by: str = "created_at",
        sort_dir: str = "desc",
        page: int = 1,
        page_size: int = 20,
    ) -> tuple[list[Device], int, int, dict[str, int]]:
        """Truy vấn danh sách thiết bị phân trang, đếm trạng thái, lọc nhóm & sắp xếp."""
        search_conditions = []
        if search:
            cleaned = search.strip()
            if cleaned:
                pattern = f"%{cls._escape_like_keyword(cleaned)}%"
                search_conditions.append(
                    or_(
                        Device.imei_1.ilike(pattern, escape="\\"),
                        Device.imei_2.ilike(pattern, escape="\\"),
                        Device.serial_number.ilike(pattern, escape="\\"),
                        Device.receipt_code.ilike(pattern, escape="\\"),
                    )
                )

        # 1 truy vấn GROUP BY status nhẹ trên phạm vi search hiện tại (tận dụng idx_devices_status)
        status_counts: dict[str, int] = {st.value: 0 for st in DeviceStatus}
        group_stmt = (
            select(Device.status, func.count())
            .where(*search_conditions)
            .group_by(Device.status)
        )
        all_total = 0
        for status_val, cnt in session.execute(group_stmt).all():
            count_int = int(cnt or 0)
            status_counts[str(status_val)] = count_int
            all_total += count_int

        conditions = list(search_conditions)
        status_values: list[str] = []
        if status is not None:
            status_values.append(status.value)
        if statuses:
            for st in statuses:
                if st.value not in status_values:
                    status_values.append(st.value)
        if len(status_values) == 1:
            conditions.append(Device.status == status_values[0])
        elif len(status_values) > 1:
            conditions.append(Device.status.in_(status_values))

        if ready_for_inspection_queue:
            conditions.append(Device.status == DeviceStatus.PENDING_INSPECTION.value)
            conditions.append(Device.device_id.in_(cls._ready_for_inspection_device_ids_subquery()))

        count_stmt = select(func.count()).select_from(Device).where(*conditions)
        total = int(session.scalar(count_stmt) or 0)
        if total == 0:
            return [], 0, all_total, status_counts

        is_asc = sort_dir == "asc"
        if sort_by == "latest_score":
            latest_score_subq = (
                select(InspectionRecord.overall_score)
                .where(InspectionRecord.device_id == Device.device_id)
                .order_by(InspectionRecord.created_at.desc(), InspectionRecord.record_id.desc())
                .limit(1)
                .scalar_subquery()
            )
            order_clauses = [
                latest_score_subq.asc().nulls_last()
                if is_asc
                else latest_score_subq.desc().nulls_last(),
                Device.created_at.desc(),
                Device.device_id.desc(),
            ]
        elif sort_by == "price":
            latest_price_subq = (
                select(
                    func.coalesce(
                        InspectionRecord.final_retail_price,
                        InspectionRecord.suggested_price,
                    )
                )
                .where(InspectionRecord.device_id == Device.device_id)
                .order_by(InspectionRecord.created_at.desc(), InspectionRecord.record_id.desc())
                .limit(1)
                .scalar_subquery()
            )
            base_price_subq = (
                select(DeviceModel.base_market_price)
                .where(DeviceModel.model_id == Device.model_id)
                .limit(1)
                .scalar_subquery()
            )
            effective_price = func.coalesce(latest_price_subq, base_price_subq)
            order_clauses = [
                effective_price.asc().nulls_last()
                if is_asc
                else effective_price.desc().nulls_last(),
                Device.created_at.desc(),
                Device.device_id.desc(),
            ]
        elif sort_by == "status":
            order_clauses = [
                Device.status.asc() if is_asc else Device.status.desc(),
                Device.created_at.desc(),
                Device.device_id.desc(),
            ]
        else:
            order_clauses = [
                Device.created_at.asc() if is_asc else Device.created_at.desc(),
                Device.device_id.asc() if is_asc else Device.device_id.desc(),
            ]

        stmt = (
            select(Device)
            .options(
                joinedload(Device.device_model),
                joinedload(Device.seller),
                selectinload(Device.images),
                selectinload(Device.inspection_records),
                selectinload(Device.replacement_histories),
            )
            .where(*conditions)
            .order_by(*order_clauses)
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
        devices = list(session.scalars(stmt).unique().all())
        return devices, total, all_total, status_counts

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
