import math
from datetime import UTC, datetime

from fastapi import UploadFile
from sqlalchemy import func
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.exceptions import BadRequestError, ConflictError, NotFoundError
from app.models import (
    AuditLog,
    Customer,
    CustomerType,
    Device,
    DeviceImage,
    DeviceModel,
    DeviceStatus,
    DeviceType,
    ImageType,
    InspectionRecord,
    OverallGrade,
    PaymentMethod,
    User,
    UserRole,
    WarrantyTicketStatus,
)
from app.models.common import generate_uuid_str
from app.repositories import DeviceRepository, InspectionRepository
from app.schemas.device import (
    DeviceDetailPayload,
    DeviceImageItemPayload,
    DeviceImageUploadPayload,
    DeviceInspectionSummaryPayload,
    DeviceListItemPayload,
    DeviceListPayload,
    DeviceModelCreateRequest,
    DeviceModelListPayload,
    DeviceModelSummaryPayload,
    DeviceModelUpdateRequest,
    DeviceReceivePayload,
    DeviceReceiveRequest,
    DeviceReplacementSummaryPayload,
    DeviceSalesSummaryPayload,
    DeviceWarrantySummaryPayload,
    ReleaseInspectionPayload,
    ReleaseInspectionRequest,
    StartInspectionPayload,
)
from app.services.image_storage import ImageStorageService
from app.services.lifecycle_timeline_service import LifecycleTimelineService
from app.services.privacy import build_masked_customer

REQUIRED_FOUR_ANGLE_IMAGES: tuple[ImageType, ...] = (
    ImageType.FRONT,
    ImageType.BACK,
    ImageType.LEFT_EDGE,
    ImageType.RIGHT_EDGE,
)

_ALLOWED_UPLOAD_STATUSES: dict[ImageType, frozenset[str]] = {
    ImageType.FRONT: frozenset({DeviceStatus.PENDING_INSPECTION.value}),
    ImageType.BACK: frozenset({DeviceStatus.PENDING_INSPECTION.value}),
    ImageType.LEFT_EDGE: frozenset({DeviceStatus.PENDING_INSPECTION.value}),
    ImageType.RIGHT_EDGE: frozenset({DeviceStatus.PENDING_INSPECTION.value}),
    ImageType.INSPECTION_DEFECT: frozenset(
        {
            DeviceStatus.INSPECTING.value,
            DeviceStatus.REFURBISHING.value,
            DeviceStatus.IN_WARRANTY.value,
        }
    ),
    ImageType.WARRANTY_INTAKE: frozenset(
        {
            DeviceStatus.SOLD.value,
            DeviceStatus.IN_WARRANTY.value,
        }
    ),
}

_MAX_RECEIPT_RETRIES = 5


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
            seller=build_masked_customer(seller),
        )

    @staticmethod
    def _build_device_not_found_error(device_id: str) -> NotFoundError:
        return NotFoundError(
            f"Không tìm thấy thiết bị '{device_id}'",
            errors=[
                {
                    "field": "device_id",
                    "message": "Hồ sơ thiết bị không tồn tại",
                    "type": "device_not_found",
                }
            ],
        )

    @classmethod
    def _ensure_device_exists(cls, session: Session, device_id: str) -> Device:
        device = DeviceRepository.get_device_by_id(session, device_id)
        if device is None:
            raise cls._build_device_not_found_error(device_id)
        return device

    @staticmethod
    def evaluate_four_angle_status(
        present_types: set[str],
    ) -> tuple[list[ImageType], list[ImageType], bool]:
        """Đánh giá trạng thái đủ 4 ảnh góc BM-01 (FRONT, BACK, LEFT_EDGE, RIGHT_EDGE)."""
        uploaded = [
            img_type for img_type in REQUIRED_FOUR_ANGLE_IMAGES if img_type.value in present_types
        ]
        missing = [
            img_type
            for img_type in REQUIRED_FOUR_ANGLE_IMAGES
            if img_type.value not in present_types
        ]
        return uploaded, missing, len(missing) == 0

    @classmethod
    def _assert_four_angle_images_complete(
        cls,
        session: Session,
        device_id: str,
    ) -> list[ImageType]:
        present_types = DeviceRepository.get_uploaded_required_angle_types(session, device_id)
        uploaded, missing, has_required = cls.evaluate_four_angle_status(present_types)
        if not has_required:
            missing_names = ", ".join(item.value for item in missing)
            raise BadRequestError(
                f"Thiết bị chưa đủ 4 ảnh góc bắt buộc BM-01 để vào hàng đợi kiểm định "
                f"(còn thiếu: {missing_names})",
                errors=[
                    {
                        "field": "image_type",
                        "message": f"Còn thiếu ảnh góc bắt buộc: {missing_names}",
                        "type": "missing_four_angle_images",
                    }
                ],
            )
        return uploaded

    @classmethod
    def ensure_four_angle_images_complete(
        cls,
        session: Session,
        device_id: str,
    ) -> list[ImageType]:
        """Cổng TR-01: chặn đưa vào hàng đợi hoặc kiểm định nếu chưa đủ 4 ảnh góc BM-01."""
        cls._ensure_device_exists(session, device_id)
        return cls._assert_four_angle_images_complete(session, device_id)

    @classmethod
    def upload_device_image(
        cls,
        session: Session,
        *,
        device_id: str,
        image_type: ImageType,
        upload_file: UploadFile,
        actor: User,
        confirm_queue: bool = False,
    ) -> DeviceImageUploadPayload:
        """Lưu ảnh multipart vào UPLOAD_DIR, ghi device_images & kiểm tra cổng TR-01."""
        device = cls._ensure_device_exists(session, device_id)
        allowed_statuses = _ALLOWED_UPLOAD_STATUSES[image_type]
        if device.status not in allowed_statuses:
            raise ConflictError(
                f"Không thể tải ảnh loại '{image_type.value}' khi thiết bị đang ở trạng thái "
                f"'{device.status}'",
                errors=[
                    {
                        "field": "image_type",
                        "message": (
                            f"Trạng thái '{device.status}' không hợp lệ cho ảnh {image_type.value}"
                        ),
                        "type": "invalid_device_status_for_image",
                    }
                ],
            )

        saved_file = ImageStorageService.save_device_image(
            device_id=device.device_id,
            image_type=image_type,
            upload_file=upload_file,
        )

        image_id = generate_uuid_str()
        device_image = DeviceImage(
            image_id=image_id,
            device_id=device.device_id,
            image_type=image_type.value,
            image_url=saved_file.image_url,
            uploaded_by=actor.user_id,
        )
        audit_log = AuditLog(
            log_id=generate_uuid_str(),
            actor_id=actor.user_id,
            action="DEVICE_IMAGE_UPLOAD",
            entity_name="device_images",
            entity_id=image_id,
            payload_json={
                "device_id": device.device_id,
                "image_type": image_type.value,
                "image_url": saved_file.image_url,
                "size_bytes": saved_file.size_bytes,
                "confirm_queue": confirm_queue,
            },
        )

        try:
            DeviceRepository.add_device_image(session, device_image)
            DeviceRepository.add_audit_log(session, audit_log)
            session.flush()

            present_types = DeviceRepository.get_uploaded_required_angle_types(
                session, device.device_id
            )
            uploaded_required, missing_required, has_required = cls.evaluate_four_angle_status(
                present_types
            )
            if confirm_queue and not has_required:
                missing_names = ", ".join(item.value for item in missing_required)
                raise BadRequestError(
                    f"Chưa đủ 4 ảnh góc bắt buộc BM-01 để xác nhận đưa vào hàng đợi kiểm định "
                    f"(còn thiếu: {missing_names})",
                    errors=[
                        {
                            "field": "confirm_queue",
                            "message": f"Còn thiếu ảnh góc bắt buộc: {missing_names}",
                            "type": "missing_four_angle_images",
                        }
                    ],
                )

            total_images = DeviceRepository.count_device_images(session, device.device_id)
            session.commit()
            session.refresh(device_image)
        except Exception:
            session.rollback()
            ImageStorageService.delete_quietly(saved_file.absolute_path)
            raise

        ready_for_queue = (
            device.status == DeviceStatus.PENDING_INSPECTION.value and has_required
        )
        return DeviceImageUploadPayload(
            image=DeviceImageItemPayload.model_validate(device_image),
            device_id=device.device_id,
            status=DeviceStatus(device.status),
            has_required_images=has_required,
            ready_for_inspection_queue=ready_for_queue,
            uploaded_required_image_types=uploaded_required,
            missing_image_types=missing_required,
            total_images=total_images,
        )

    @staticmethod
    def _pick_thumbnail_url(images: list[DeviceImage]) -> str | None:
        sorted_images = sorted(images, key=lambda img: (img.created_at, img.image_id))
        for img in sorted_images:
            if img.image_type == ImageType.FRONT.value:
                return img.image_url
        return sorted_images[0].image_url if sorted_images else None

    @staticmethod
    def _pick_latest_inspection(records: list[InspectionRecord]) -> InspectionRecord | None:
        if not records:
            return None
        return max(records, key=lambda rec: (rec.created_at, rec.record_id))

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
    ) -> DeviceListPayload:
        """Liệt kê danh sách thiết bị phân trang, đếm 9 trạng thái, lọc nhóm & sắp xếp."""
        devices, total, all_total, status_counts = DeviceRepository.list_devices(
            session,
            status=status,
            statuses=statuses,
            search=search,
            ready_for_inspection_queue=ready_for_inspection_queue,
            sort_by=sort_by,
            sort_dir=sort_dir,
            page=page,
            page_size=page_size,
        )
        items: list[DeviceListItemPayload] = []
        for device in devices:
            present_types = {img.image_type for img in device.images}
            uploaded_required, missing_required, has_required = cls.evaluate_four_angle_status(
                present_types
            )
            latest_record = cls._pick_latest_inspection(device.inspection_records)
            replacement_count = sum(
                int(rep.quantity or 1) for rep in device.replacement_histories
            )
            items.append(
                DeviceListItemPayload(
                    device_id=device.device_id,
                    receipt_code=device.receipt_code,
                    model_id=device.model_id,
                    imei_1=device.imei_1,
                    imei_2=device.imei_2,
                    serial_number=device.serial_number,
                    color=device.color,
                    status=DeviceStatus(device.status),
                    has_required_images=has_required,
                    ready_for_inspection_queue=(
                        device.status == DeviceStatus.PENDING_INSPECTION.value and has_required
                    ),
                    uploaded_required_image_types=uploaded_required,
                    missing_image_types=missing_required,
                    total_images=len(device.images),
                    thumbnail_url=cls._pick_thumbnail_url(device.images),
                    latest_grade=(
                        OverallGrade(latest_record.overall_grade)
                        if latest_record is not None
                        else None
                    ),
                    latest_score=(
                        latest_record.overall_score if latest_record is not None else None
                    ),
                    latest_suggested_price=(
                        latest_record.suggested_price if latest_record is not None else None
                    ),
                    latest_final_retail_price=(
                        latest_record.final_retail_price if latest_record is not None else None
                    ),
                    replacement_count=replacement_count,
                    created_at=device.created_at,
                    updated_at=device.updated_at,
                    device_model=DeviceModelSummaryPayload.model_validate(device.device_model),
                    seller=build_masked_customer(device.seller),
                )
            )

        total_pages = math.ceil(total / page_size) if total > 0 else 0
        return DeviceListPayload(
            items=items,
            total=total,
            all_total=all_total,
            status_counts=status_counts,
            page=page,
            page_size=page_size,
            total_pages=total_pages,
        )

    @classmethod
    def get_device_detail(
        cls,
        session: Session,
        *,
        device_id: str,
        actor: User | None = None,
    ) -> DeviceDetailPayload:
        """Lấy chi tiết thiết bị, ảnh 4 góc, tóm tắt vòng đời, timeline & masking PII."""
        device = DeviceRepository.get_device_with_lifecycle(session, device_id)
        if device is None:
            raise cls._build_device_not_found_error(device_id)

        hide_unit_cost = actor is not None and actor.role == UserRole.TECHNICIAN.value

        sorted_images = sorted(
            device.images,
            key=lambda img: (img.created_at, img.image_id),
        )
        present_types = {img.image_type for img in sorted_images}
        uploaded_required, missing_required, has_required = cls.evaluate_four_angle_status(
            present_types
        )

        latest_record = cls._pick_latest_inspection(device.inspection_records)
        latest_inspection = (
            DeviceInspectionSummaryPayload(
                record_id=latest_record.record_id,
                technician_id=latest_record.technician_id,
                technician_name=(
                    latest_record.technician.full_name if latest_record.technician else None
                ),
                approved_by=latest_record.approved_by,
                overall_score=latest_record.overall_score,
                overall_grade=OverallGrade(latest_record.overall_grade),
                total_replacement_cost=latest_record.total_replacement_cost,
                suggested_price=latest_record.suggested_price,
                final_retail_price=latest_record.final_retail_price,
                seller_agreed=latest_record.seller_agreed,
                is_locked=latest_record.is_locked,
                locked_at=latest_record.locked_at,
                created_at=latest_record.created_at,
            )
            if latest_record is not None
            else None
        )

        sorted_replacements = sorted(
            device.replacement_histories,
            key=lambda rep: (rep.replaced_at, rep.replacement_id),
        )
        replacements = [
            DeviceReplacementSummaryPayload(
                replacement_id=rep.replacement_id,
                record_id=rep.record_id,
                part_id=rep.part_id,
                part_code=rep.spare_part.part_code if rep.spare_part else rep.part_id,
                part_name=rep.spare_part.part_name if rep.spare_part else rep.part_id,
                criteria_id=rep.criteria_id,
                quantity=rep.quantity,
                unit_cost_snapshot=None if hide_unit_cost else rep.unit_cost_snapshot,
                approved_by=rep.approved_by,
                approved_by_name=rep.approver.full_name if rep.approver else None,
                replaced_by=rep.replaced_by,
                replaced_by_name=rep.replacer.full_name if rep.replacer else None,
                replaced_at=rep.replaced_at,
            )
            for rep in sorted_replacements
        ]

        invoice = device.sales_invoice
        sales_invoice = (
            DeviceSalesSummaryPayload(
                invoice_id=invoice.invoice_id,
                invoice_code=invoice.invoice_code,
                salesperson_id=invoice.salesperson_id,
                salesperson_name=invoice.salesperson.full_name if invoice.salesperson else None,
                sale_price=invoice.sale_price,
                payment_method=PaymentMethod(invoice.payment_method),
                warranty_months=invoice.warranty_months,
                warranty_start_date=invoice.warranty_start_date,
                warranty_end_date=invoice.warranty_end_date,
                sold_at=invoice.sold_at,
                buyer=build_masked_customer(invoice.buyer),
            )
            if invoice is not None
            else None
        )

        sorted_tickets = sorted(
            device.warranty_tickets,
            key=lambda wt: (wt.created_at, wt.ticket_id),
        )
        warranty_tickets = [
            DeviceWarrantySummaryPayload(
                ticket_id=wt.ticket_id,
                ticket_code=wt.ticket_code,
                invoice_id=wt.invoice_id,
                received_by=wt.received_by,
                received_by_name=wt.receiver.full_name if wt.receiver else None,
                technician_id=wt.technician_id,
                technician_name=wt.technician.full_name if wt.technician else None,
                issue_description=wt.issue_description,
                intake_image_url=wt.intake_image_url,
                ticket_status=WarrantyTicketStatus(wt.ticket_status),
                resolution_note=wt.resolution_note,
                created_at=wt.created_at,
                closed_at=wt.closed_at,
            )
            for wt in sorted_tickets
        ]

        audit_logs = DeviceRepository.list_device_audit_logs(session, device=device)
        timeline = LifecycleTimelineService.build_timeline(
            device,
            audit_logs,
            hide_unit_cost=hide_unit_cost,
        )

        return DeviceDetailPayload(
            device_id=device.device_id,
            receipt_code=device.receipt_code,
            model_id=device.model_id,
            seller_id=device.seller_id,
            received_by=device.received_by,
            received_by_name=device.receiver.full_name if device.receiver else None,
            imei_1=device.imei_1,
            imei_2=device.imei_2,
            serial_number=device.serial_number,
            color=device.color,
            accessories_note=device.accessories_note,
            initial_condition_note=device.initial_condition_note,
            qr_code=device.qr_code,
            specs_json=device.specs_json,
            status=DeviceStatus(device.status),
            has_required_images=has_required,
            ready_for_inspection_queue=(
                device.status == DeviceStatus.PENDING_INSPECTION.value and has_required
            ),
            uploaded_required_image_types=uploaded_required,
            missing_image_types=missing_required,
            total_images=len(sorted_images),
            created_at=device.created_at,
            updated_at=device.updated_at,
            device_model=DeviceModelSummaryPayload.model_validate(device.device_model),
            seller=build_masked_customer(device.seller),
            images=[DeviceImageItemPayload.model_validate(img) for img in sorted_images],
            latest_inspection=latest_inspection,
            replacements=replacements,
            sales_invoice=sales_invoice,
            warranty_tickets=warranty_tickets,
            timeline=timeline,
        )

    @classmethod
    def start_inspection(
        cls,
        session: Session,
        *,
        device_id: str,
        actor: User,
    ) -> StartInspectionPayload:
        """Khóa nhận máy nguyên tử PENDING_INSPECTION -> INSPECTING chống trùng thợ (TR-02)."""
        device = DeviceRepository.get_device_for_update(session, device_id)
        if device is None:
            session.rollback()
            raise cls._build_device_not_found_error(device_id)

        if device.status == DeviceStatus.INSPECTING.value:
            latest_start_log = DeviceRepository.get_latest_device_audit_log_by_action(
                session,
                device_id=device.device_id,
                action="START_INSPECTION",
            )
            holder_name = (
                latest_start_log.actor.full_name
                if latest_start_log is not None and latest_start_log.actor is not None
                else None
            )
            holder_suffix = (
                f" (đang được Kỹ thuật viên {holder_name} kiểm định)"
                if holder_name
                else ""
            )
            session.rollback()
            raise ConflictError(
                f"Thiết bị '{device.receipt_code}' đã được nhận kiểm định trước đó"
                f"{holder_suffix}",
                errors=[
                    {
                        "field": "status",
                        "message": (
                            f"Máy đã ở trạng thái INSPECTING{holder_suffix}, "
                            "không thể nhận kiểm trùng (TR-02)"
                        ),
                        "type": "inspection_already_started",
                    }
                ],
            )

        if device.status != DeviceStatus.PENDING_INSPECTION.value:
            current_status = device.status
            session.rollback()
            raise ConflictError(
                f"Không thể nhận kiểm định khi thiết bị đang ở trạng thái '{current_status}' "
                "(yêu cầu PENDING_INSPECTION)",
                errors=[
                    {
                        "field": "status",
                        "message": (
                            f"Chuyển trạng thái từ '{current_status}' sang 'INSPECTING' "
                            "vi phạm vòng đời BR-02"
                        ),
                        "type": "invalid_device_status_transition",
                    }
                ],
            )

        try:
            cls._assert_four_angle_images_complete(session, device.device_id)
        except Exception:
            session.rollback()
            raise

        previous_status = DeviceStatus(device.status)
        device.status = DeviceStatus.INSPECTING.value
        audit_log = AuditLog(
            log_id=generate_uuid_str(),
            actor_id=actor.user_id,
            action="START_INSPECTION",
            entity_name="devices",
            entity_id=device.device_id,
            payload_json={
                "device_id": device.device_id,
                "receipt_code": device.receipt_code,
                "from_status": previous_status.value,
                "to_status": DeviceStatus.INSPECTING.value,
                "technician_id": actor.user_id,
            },
        )
        DeviceRepository.add_audit_log(session, audit_log)
        device_model = cls._ensure_model_exists(session, device.model_id)
        session.commit()
        session.refresh(device)
        session.refresh(audit_log)

        return StartInspectionPayload(
            device_id=device.device_id,
            receipt_code=device.receipt_code,
            model_id=device.model_id,
            imei_1=device.imei_1,
            imei_2=device.imei_2,
            serial_number=device.serial_number,
            color=device.color,
            previous_status=previous_status,
            status=DeviceStatus(device.status),
            started_by=actor.user_id,
            started_by_name=actor.full_name,
            started_at=audit_log.created_at,
            has_required_images=True,
            device_model=DeviceModelSummaryPayload.model_validate(device_model),
        )

    @classmethod
    def release_inspection(
        cls,
        session: Session,
        *,
        device_id: str,
        payload: ReleaseInspectionRequest,
        actor: User,
    ) -> ReleaseInspectionPayload:
        """Admin nhả khóa máy kẹt ở INSPECTING về PENDING_INSPECTION khi chưa nộp phiếu BM-02."""
        device = DeviceRepository.get_device_for_update(session, device_id)
        if device is None:
            session.rollback()
            raise cls._build_device_not_found_error(device_id)

        if device.status != DeviceStatus.INSPECTING.value:
            current_status = device.status
            session.rollback()
            raise ConflictError(
                f"Chỉ có thể nhả khóa kiểm định khi thiết bị đang ở trạng thái 'INSPECTING' "
                f"(hiện tại: '{current_status}')",
                errors=[
                    {
                        "field": "status",
                        "message": (
                            f"Thiết bị ở trạng thái '{current_status}' không thể nhả khóa kiểm định"
                        ),
                        "type": "invalid_device_status_for_release_inspection",
                    }
                ],
            )

        existing_record = InspectionRepository.get_latest_record_by_device_id(
            session,
            device.device_id,
        )
        if existing_record is not None:
            session.rollback()
            raise ConflictError(
                f"Thiết bị '{device.receipt_code}' đã có phiếu kiểm định nộp lên hệ thống, "
                "không thể nhả khóa kiểm định về hàng đợi",
                errors=[
                    {
                        "field": "status",
                        "message": (
                            "Phiếu kiểm định BM-02 đã được ghi nhận (đang chờ quyết định người bán)"
                        ),
                        "type": "inspection_already_submitted",
                    }
                ],
            )

        latest_start_log = DeviceRepository.get_latest_device_audit_log_by_action(
            session,
            device_id=device.device_id,
            action="START_INSPECTION",
        )
        previous_holder_id = latest_start_log.actor_id if latest_start_log is not None else None
        previous_holder_name = (
            latest_start_log.actor.full_name
            if latest_start_log is not None and latest_start_log.actor is not None
            else None
        )

        present_types = DeviceRepository.get_uploaded_required_angle_types(
            session,
            device.device_id,
        )
        _, _, has_required = cls.evaluate_four_angle_status(present_types)

        previous_status = DeviceStatus(device.status)
        device.status = DeviceStatus.PENDING_INSPECTION.value
        device.updated_at = func.current_timestamp()

        audit_log = AuditLog(
            log_id=generate_uuid_str(),
            actor_id=actor.user_id,
            action="RELEASE_INSPECTION",
            entity_name="devices",
            entity_id=device.device_id,
            payload_json={
                "device_id": device.device_id,
                "receipt_code": device.receipt_code,
                "from_status": previous_status.value,
                "to_status": DeviceStatus.PENDING_INSPECTION.value,
                "previous_holder_id": previous_holder_id,
                "previous_holder_name": previous_holder_name,
                "reason": payload.reason,
            },
        )
        DeviceRepository.add_audit_log(session, audit_log)
        device_model = cls._ensure_model_exists(session, device.model_id)
        session.commit()
        session.refresh(device)
        session.refresh(audit_log)

        return ReleaseInspectionPayload(
            device_id=device.device_id,
            receipt_code=device.receipt_code,
            model_id=device.model_id,
            imei_1=device.imei_1,
            previous_status=previous_status,
            status=DeviceStatus(device.status),
            previous_holder_id=previous_holder_id,
            previous_holder_name=previous_holder_name,
            released_by=actor.user_id,
            released_by_name=actor.full_name,
            released_at=audit_log.created_at,
            reason=payload.reason,
            ready_for_inspection_queue=has_required,
            device_model=DeviceModelSummaryPayload.model_validate(device_model),
        )

    @staticmethod
    def list_device_models(
        session: Session,
        *,
        device_type: DeviceType | None = None,
        search: str | None = None,
    ) -> DeviceModelListPayload:
        """Lấy danh mục dòng máy hiện có phục vụ form tiếp nhận BM-01 và tra cứu."""
        models = DeviceRepository.list_device_models(
            session,
            device_type=device_type.value if device_type is not None else None,
            search=search,
        )
        items = [DeviceModelSummaryPayload.model_validate(model) for model in models]
        return DeviceModelListPayload(total=len(items), items=items)

    @classmethod
    def create_device_model(
        cls,
        session: Session,
        payload: DeviceModelCreateRequest,
        *,
        actor: User,
    ) -> DeviceModelSummaryPayload:
        """Thêm mới một dòng máy và giá tham chiếu thị trường gốc (ADMIN-only, FR-13)."""
        duplicated = DeviceRepository.find_model_by_signature(
            session,
            brand=payload.brand,
            model_name=payload.model_name,
            storage_capacity=payload.storage_capacity,
        )
        if duplicated is not None:
            model_label = f"{payload.brand} {payload.model_name} {payload.storage_capacity}"
            raise ConflictError(
                f"Dòng máy '{model_label}' đã tồn tại trong danh mục thiết bị",
                errors=[
                    {
                        "field": "model_name",
                        "message": (
                            f"Tổ hợp hãng, tên dòng máy và dung lượng '{model_label}' đã tồn tại"
                        ),
                        "type": "device_model_duplicate",
                    }
                ],
            )

        now_naive = datetime.now(UTC).replace(tzinfo=None)
        model = DeviceModel(
            model_id=generate_uuid_str(),
            device_type=payload.device_type.value,
            brand=payload.brand,
            model_name=payload.model_name,
            storage_capacity=payload.storage_capacity,
            base_market_price=payload.base_market_price,
            updated_at=now_naive,
        )
        DeviceRepository.add_device_model(session, model)

        audit_log = AuditLog(
            log_id=generate_uuid_str(),
            actor_id=actor.user_id,
            action="DEVICE_MODEL_CREATE",
            entity_name="device_models",
            entity_id=model.model_id,
            payload_json={
                "device_type": model.device_type,
                "brand": model.brand,
                "model_name": model.model_name,
                "storage_capacity": model.storage_capacity,
                "base_market_price": str(model.base_market_price),
            },
        )
        DeviceRepository.add_audit_log(session, audit_log)

        try:
            session.commit()
        except IntegrityError as exc:
            session.rollback()
            raise ConflictError(
                "Dòng máy với cùng hãng, tên máy và dung lượng đã tồn tại trong danh mục",
                errors=[
                    {
                        "field": "model_name",
                        "message": "Trùng ràng buộc duy nhất trên danh mục dòng máy",
                        "type": "device_model_duplicate",
                    }
                ],
            ) from exc

        session.refresh(model)
        return DeviceModelSummaryPayload.model_validate(model)

    @classmethod
    def update_device_model(
        cls,
        session: Session,
        model_id: str,
        payload: DeviceModelUpdateRequest,
        *,
        actor: User,
    ) -> DeviceModelSummaryPayload:
        """Cập nhật thông tin dòng máy hoặc giá tham chiếu thị trường (ADMIN-only, FR-13)."""
        model = DeviceRepository.get_model_for_update(session, model_id)
        if model is None:
            raise NotFoundError(
                f"Không tìm thấy dòng máy '{model_id}' trong danh mục thiết bị",
                errors=[
                    {
                        "field": "model_id",
                        "message": "Dòng máy không tồn tại",
                        "type": "model_not_found",
                    }
                ],
            )

        next_device_type = (
            payload.device_type.value if payload.device_type is not None else model.device_type
        )
        next_brand = payload.brand if payload.brand is not None else model.brand
        next_model_name = payload.model_name if payload.model_name is not None else model.model_name
        next_storage = (
            payload.storage_capacity
            if payload.storage_capacity is not None
            else model.storage_capacity
        )
        next_price = (
            payload.base_market_price
            if payload.base_market_price is not None
            else model.base_market_price
        )

        duplicated = DeviceRepository.find_model_by_signature(
            session,
            brand=next_brand,
            model_name=next_model_name,
            storage_capacity=next_storage,
            exclude_model_id=model.model_id,
        )
        if duplicated is not None:
            model_label = f"{next_brand} {next_model_name} {next_storage}"
            raise ConflictError(
                f"Dòng máy '{model_label}' đã tồn tại trong danh mục thiết bị",
                errors=[
                    {
                        "field": "model_name",
                        "message": (
                            f"Tổ hợp hãng, tên dòng máy và dung lượng '{model_label}' đã tồn tại"
                        ),
                        "type": "device_model_duplicate",
                    }
                ],
            )

        changes: dict[str, dict[str, str]] = {}
        if next_device_type != model.device_type:
            changes["device_type"] = {"before": model.device_type, "after": next_device_type}
            model.device_type = next_device_type
        if next_brand != model.brand:
            changes["brand"] = {"before": model.brand, "after": next_brand}
            model.brand = next_brand
        if next_model_name != model.model_name:
            changes["model_name"] = {"before": model.model_name, "after": next_model_name}
            model.model_name = next_model_name
        if next_storage != model.storage_capacity:
            changes["storage_capacity"] = {
                "before": model.storage_capacity,
                "after": next_storage,
            }
            model.storage_capacity = next_storage
        if next_price != model.base_market_price:
            changes["base_market_price"] = {
                "before": str(model.base_market_price),
                "after": str(next_price),
            }
            model.base_market_price = next_price

        model.updated_at = datetime.now(UTC).replace(tzinfo=None)

        audit_log = AuditLog(
            log_id=generate_uuid_str(),
            actor_id=actor.user_id,
            action="DEVICE_MODEL_UPDATE",
            entity_name="device_models",
            entity_id=model.model_id,
            payload_json={
                "model_label": f"{model.brand} {model.model_name} {model.storage_capacity}",
                "changes": changes,
            },
        )
        DeviceRepository.add_audit_log(session, audit_log)

        try:
            session.commit()
        except IntegrityError as exc:
            session.rollback()
            raise ConflictError(
                "Dòng máy với cùng hãng, tên máy và dung lượng đã tồn tại trong danh mục",
                errors=[
                    {
                        "field": "model_name",
                        "message": "Trùng ràng buộc duy nhất trên danh mục dòng máy",
                        "type": "device_model_duplicate",
                    }
                ],
            ) from exc

        session.refresh(model)
        return DeviceModelSummaryPayload.model_validate(model)
