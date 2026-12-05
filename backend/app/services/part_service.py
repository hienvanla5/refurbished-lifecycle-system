import math
from decimal import Decimal

from sqlalchemy import func
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.exceptions import BadRequestError, ConflictError, NotFoundError
from app.models import AuditLog, DeviceModel, DeviceStatus, PartCompatibility, SparePart, User
from app.models.common import generate_uuid_str
from app.repositories import PartRepository
from app.schemas.device import IMEI_PATTERN, DeviceModelSummaryPayload
from app.schemas.part import (
    DeviceImeiSessionSummaryPayload,
    DeviceReplacementByImeiItemPayload,
    DeviceReplacementsByImeiPayload,
    PartCompatibilityAssignPayload,
    PartCompatibilityAssignRequest,
    PartCompatibilityDeletePayload,
    PartCompatibilityListPayload,
    PartCompatibilityModelPayload,
    SparePartCreateRequest,
    SparePartItemPayload,
    SparePartListPayload,
    SparePartUpdateRequest,
    StockWarningLevel,
)


class PartService:
    """Xử lý nghiệp vụ kho linh kiện, tương thích N-M và tra cứu thay thế theo IMEI (BE-018)."""

    @staticmethod
    def evaluate_stock_warning(
        stock_quantity: int,
        min_stock_threshold: int,
    ) -> tuple[bool, bool, StockWarningLevel, str | None]:
        """Đánh giá mức cảnh báo tồn kho theo ngưỡng min_stock_threshold (BR-05, TR-09)."""
        is_out_of_stock = stock_quantity == 0
        is_low_stock = stock_quantity <= min_stock_threshold
        if is_out_of_stock:
            return (
                True,
                True,
                StockWarningLevel.OUT_OF_STOCK,
                "Hết hàng trong kho (cần nhập bổ sung trước khi duyệt xuất kho)",
            )
        if is_low_stock:
            return (
                True,
                False,
                StockWarningLevel.LOW_STOCK,
                f"Tồn kho ở mức thấp ({stock_quantity} <= ngưỡng {min_stock_threshold})",
            )
        return False, False, StockWarningLevel.OK, None

    @staticmethod
    def _build_part_not_found_error(part_id: str) -> NotFoundError:
        return NotFoundError(
            f"Không tìm thấy linh kiện '{part_id}' trong kho",
            errors=[
                {
                    "field": "part_id",
                    "message": "Linh kiện yêu cầu không tồn tại",
                    "type": "part_not_found",
                }
            ],
        )

    @staticmethod
    def _ensure_models_exist(session: Session, model_ids: list[str]) -> dict[str, DeviceModel]:
        unique_ids = list(dict.fromkeys(model_ids))
        models_map = PartRepository.get_models_by_ids(session, unique_ids)
        missing_ids = [model_id for model_id in unique_ids if model_id not in models_map]
        if missing_ids:
            raise NotFoundError(
                f"Không tìm thấy dòng máy '{missing_ids[0]}' trong danh mục thiết bị",
                errors=[
                    {
                        "field": "model_id",
                        "message": f"Các dòng máy không tồn tại: {', '.join(missing_ids)}",
                        "type": "model_not_found",
                    }
                ],
            )
        return models_map

    @staticmethod
    def _serialize_compatibility(compat: PartCompatibility) -> PartCompatibilityModelPayload:
        return PartCompatibilityModelPayload(
            compatibility_id=compat.compatibility_id,
            part_id=compat.part_id,
            model_id=compat.model_id,
            technical_note=compat.technical_note,
            device_model=DeviceModelSummaryPayload.model_validate(compat.device_model),
        )

    @classmethod
    def _serialize_part(cls, part: SparePart) -> SparePartItemPayload:
        is_low_stock, is_out_of_stock, warning_level, warning_message = (
            cls.evaluate_stock_warning(part.stock_quantity, part.min_stock_threshold)
        )
        sorted_compatibilities = sorted(
            part.compatibilities,
            key=lambda comp: (
                comp.device_model.brand if comp.device_model else "",
                comp.device_model.model_name if comp.device_model else "",
                comp.device_model.storage_capacity if comp.device_model else "",
                comp.compatibility_id,
            ),
        )
        return SparePartItemPayload(
            part_id=part.part_id,
            part_code=part.part_code,
            part_name=part.part_name,
            category=part.category,
            unit_price=part.unit_price,
            stock_quantity=part.stock_quantity,
            min_stock_threshold=part.min_stock_threshold,
            is_low_stock=is_low_stock,
            is_out_of_stock=is_out_of_stock,
            stock_warning_level=warning_level,
            stock_warning_message=warning_message,
            updated_at=part.updated_at,
            compatibilities=[
                cls._serialize_compatibility(comp) for comp in sorted_compatibilities
            ],
        )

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
        *,
        part_code: str | None = None,
    ) -> ConflictError | None:
        constraint_name = cls._extract_pg_constraint_name(exc).lower()
        error_text = str(exc.orig or exc).lower()
        combined = f"{constraint_name} {error_text}"
        if "part_code" in combined:
            code_label = f" '{part_code}'" if part_code else ""
            return ConflictError(
                f"Mã linh kiện{code_label} đã tồn tại trong kho",
                errors=[
                    {
                        "field": "part_code",
                        "message": "Mã linh kiện bị trùng lặp trong bảng spare_parts",
                        "type": "part_code_duplicate",
                    }
                ],
            )
        if "uq_part_compatibilities_part_model" in combined or "part_compatibilities" in combined:
            return ConflictError(
                "Linh kiện đã được gán tương thích với dòng máy này trước đó",
                errors=[
                    {
                        "field": "model_id",
                        "message": "Cặp (part_id, model_id) đã tồn tại trong part_compatibilities",
                        "type": "compatibility_already_exists",
                    }
                ],
            )
        return None

    @classmethod
    def list_parts(
        cls,
        session: Session,
        *,
        model_id: str | None = None,
        category: str | None = None,
        low_stock_only: bool = False,
        out_of_stock_only: bool = False,
        in_stock_only: bool = False,
        search: str | None = None,
        page: int = 1,
        page_size: int = 20,
    ) -> SparePartListPayload:
        """Liệt kê linh kiện kho kèm lọc tương thích model_id và cảnh báo dưới ngưỡng."""
        parts, total = PartRepository.list_parts(
            session,
            model_id=model_id,
            category=category,
            low_stock_only=low_stock_only,
            out_of_stock_only=out_of_stock_only,
            in_stock_only=in_stock_only,
            search=search,
            page=page,
            page_size=page_size,
        )
        low_stock_count, out_of_stock_count = PartRepository.count_stock_alerts(session)
        total_pages = math.ceil(total / page_size) if total > 0 else 0
        return SparePartListPayload(
            items=[cls._serialize_part(part) for part in parts],
            total=total,
            page=page,
            page_size=page_size,
            total_pages=total_pages,
            low_stock_count=low_stock_count,
            out_of_stock_count=out_of_stock_count,
        )

    @classmethod
    def get_part_detail(cls, session: Session, *, part_id: str) -> SparePartItemPayload:
        """Lấy chi tiết một linh kiện cùng trạng thái tồn kho và danh sách dòng máy tương thích."""
        part = PartRepository.get_part_by_id(session, part_id, with_compatibilities=True)
        if part is None:
            raise cls._build_part_not_found_error(part_id)
        return cls._serialize_part(part)

    @classmethod
    def create_part(
        cls,
        session: Session,
        *,
        payload: SparePartCreateRequest,
        actor: User,
    ) -> SparePartItemPayload:
        """Tạo linh kiện mới trong kho (kèm tùy chọn gán tương thích N-M ban đầu)."""
        existing = PartRepository.get_part_by_code(session, payload.part_code)
        if existing is not None:
            raise ConflictError(
                f"Mã linh kiện '{payload.part_code}' đã tồn tại trong kho",
                errors=[
                    {
                        "field": "part_code",
                        "message": "Mã linh kiện bị trùng lặp trong bảng spare_parts",
                        "type": "part_code_duplicate",
                    }
                ],
            )

        compat_inputs = payload.compatibilities or []
        if compat_inputs:
            cls._ensure_models_exist(session, [item.model_id for item in compat_inputs])

        part_id = generate_uuid_str()
        part = SparePart(
            part_id=part_id,
            part_code=payload.part_code,
            part_name=payload.part_name,
            category=payload.category,
            unit_price=payload.unit_price,
            stock_quantity=payload.stock_quantity,
            min_stock_threshold=payload.min_stock_threshold,
        )
        compatibilities = [
            PartCompatibility(
                compatibility_id=generate_uuid_str(),
                part_id=part_id,
                model_id=item.model_id,
                technical_note=item.technical_note,
            )
            for item in compat_inputs
        ]
        audit_log = AuditLog(
            log_id=generate_uuid_str(),
            actor_id=actor.user_id,
            action="PART_CREATE",
            entity_name="spare_parts",
            entity_id=part_id,
            payload_json={
                "part_code": payload.part_code,
                "part_name": payload.part_name,
                "category": payload.category,
                "unit_price": str(payload.unit_price),
                "stock_quantity": payload.stock_quantity,
                "min_stock_threshold": payload.min_stock_threshold,
                "compatible_model_ids": [item.model_id for item in compat_inputs],
            },
        )

        try:
            with session.begin_nested():
                PartRepository.add_part(session, part)
                session.flush()
                if compatibilities:
                    PartRepository.add_compatibilities(session, compatibilities)
                PartRepository.add_audit_log(session, audit_log)
                session.flush()
        except IntegrityError as exc:
            conflict = cls._build_conflict_from_integrity_error(exc, part_code=payload.part_code)
            session.rollback()
            if conflict is not None:
                raise conflict from exc
            raise

        session.commit()
        created = PartRepository.get_part_by_id(session, part_id, with_compatibilities=True)
        assert created is not None
        return cls._serialize_part(created)

    @classmethod
    def update_part(
        cls,
        session: Session,
        *,
        part_id: str,
        payload: SparePartUpdateRequest,
        actor: User,
    ) -> SparePartItemPayload:
        """Cập nhật thông tin, đơn giá hoặc tồn kho linh kiện bằng khóa hàng nguyên tử."""
        part = PartRepository.get_part_for_update(session, part_id)
        if part is None:
            session.rollback()
            raise cls._build_part_not_found_error(part_id)

        if payload.part_code is not None and payload.part_code != part.part_code:
            duplicate = PartRepository.get_part_by_code(
                session,
                payload.part_code,
                exclude_part_id=part_id,
            )
            if duplicate is not None:
                session.rollback()
                raise ConflictError(
                    f"Mã linh kiện '{payload.part_code}' đã tồn tại trong kho",
                    errors=[
                        {
                            "field": "part_code",
                            "message": "Mã linh kiện bị trùng lặp trong bảng spare_parts",
                            "type": "part_code_duplicate",
                        }
                    ],
                )

        previous_snapshot = {
            "part_code": part.part_code,
            "part_name": part.part_name,
            "category": part.category,
            "unit_price": str(part.unit_price),
            "stock_quantity": part.stock_quantity,
            "min_stock_threshold": part.min_stock_threshold,
        }

        if payload.stock_delta is not None:
            target_stock = part.stock_quantity + payload.stock_delta
            if target_stock < 0:
                current_stock = part.stock_quantity
                session.rollback()
                raise ConflictError(
                    f"Số lượng tồn kho sau điều chỉnh không thể âm "
                    f"(hiện còn {current_stock}, điều chỉnh {payload.stock_delta})",
                    errors=[
                        {
                            "field": "stock_delta",
                            "message": "Tồn kho linh kiện không đủ để trừ theo stock_delta",
                            "type": "insufficient_stock_for_adjustment",
                        }
                    ],
                )
            part.stock_quantity = target_stock
        elif payload.stock_quantity is not None:
            part.stock_quantity = payload.stock_quantity

        if payload.part_code is not None:
            part.part_code = payload.part_code
        if payload.part_name is not None:
            part.part_name = payload.part_name
        if payload.category is not None:
            part.category = payload.category
        if payload.unit_price is not None:
            part.unit_price = payload.unit_price
        if payload.min_stock_threshold is not None:
            part.min_stock_threshold = payload.min_stock_threshold

        # Đảm bảo updated_at luôn cập nhật kể cả khi điều chỉnh giá trị bằng hiện tại
        part.updated_at = func.current_timestamp()

        audit_log = AuditLog(
            log_id=generate_uuid_str(),
            actor_id=actor.user_id,
            action="PART_UPDATE",
            entity_name="spare_parts",
            entity_id=part_id,
            payload_json={
                "before": previous_snapshot,
                "after": {
                    "part_code": part.part_code,
                    "part_name": part.part_name,
                    "category": part.category,
                    "unit_price": str(part.unit_price),
                    "stock_quantity": part.stock_quantity,
                    "min_stock_threshold": part.min_stock_threshold,
                },
            },
        )

        try:
            with session.begin_nested():
                PartRepository.add_audit_log(session, audit_log)
                session.flush()
        except IntegrityError as exc:
            conflict = cls._build_conflict_from_integrity_error(exc, part_code=payload.part_code)
            session.rollback()
            if conflict is not None:
                raise conflict from exc
            raise

        session.commit()
        session.expire_all()
        updated = PartRepository.get_part_by_id(session, part_id, with_compatibilities=True)
        assert updated is not None
        return cls._serialize_part(updated)

    @classmethod
    def list_compatibilities(
        cls,
        session: Session,
        *,
        part_id: str,
    ) -> PartCompatibilityListPayload:
        """Lấy danh sách dòng máy tương thích với một linh kiện."""
        part = PartRepository.get_part_by_id(session, part_id)
        if part is None:
            raise cls._build_part_not_found_error(part_id)

        compatibilities = PartRepository.list_compatibilities(session, part_id)
        serialized = [cls._serialize_compatibility(item) for item in compatibilities]
        return PartCompatibilityListPayload(
            part_id=part.part_id,
            part_code=part.part_code,
            part_name=part.part_name,
            total=len(serialized),
            items=serialized,
        )

    @classmethod
    def assign_compatibilities(
        cls,
        session: Session,
        *,
        part_id: str,
        payload: PartCompatibilityAssignRequest,
        actor: User,
    ) -> PartCompatibilityAssignPayload:
        """Gán 1 hoặc nhiều dòng máy tương thích vào bảng part_compatibilities."""
        part = PartRepository.get_part_by_id(session, part_id)
        if part is None:
            raise cls._build_part_not_found_error(part_id)

        items = payload.normalized_items()
        model_ids = [item.model_id for item in items]
        models_map = cls._ensure_models_exist(session, model_ids)

        existing_model_ids = PartRepository.get_existing_compatible_model_ids(
            session,
            part_id=part_id,
            model_ids=model_ids,
        )
        if existing_model_ids:
            duplicated = sorted(existing_model_ids)
            raise ConflictError(
                f"Linh kiện '{part.part_code}' đã được gán tương thích với dòng máy "
                f"'{duplicated[0]}' trước đó",
                errors=[
                    {
                        "field": "model_id",
                        "message": f"Đã tồn tại tương thích cho model_id: {', '.join(duplicated)}",
                        "type": "compatibility_already_exists",
                    }
                ],
            )

        new_records = [
            PartCompatibility(
                compatibility_id=generate_uuid_str(),
                part_id=part_id,
                model_id=item.model_id,
                technical_note=item.technical_note,
            )
            for item in items
        ]
        audit_log = AuditLog(
            log_id=generate_uuid_str(),
            actor_id=actor.user_id,
            action="PART_COMPATIBILITY_ADD",
            entity_name="part_compatibilities",
            entity_id=new_records[0].compatibility_id,
            payload_json={
                "part_id": part_id,
                "part_code": part.part_code,
                "added": [
                    {
                        "compatibility_id": rec.compatibility_id,
                        "model_id": rec.model_id,
                        "technical_note": rec.technical_note,
                    }
                    for rec in new_records
                ],
            },
        )

        try:
            with session.begin_nested():
                PartRepository.add_compatibilities(session, new_records)
                PartRepository.add_audit_log(session, audit_log)
                session.flush()
        except IntegrityError as exc:
            conflict = cls._build_conflict_from_integrity_error(exc)
            session.rollback()
            if conflict is not None:
                raise conflict from exc
            raise

        session.commit()

        added_items = [
            PartCompatibilityModelPayload(
                compatibility_id=rec.compatibility_id,
                part_id=rec.part_id,
                model_id=rec.model_id,
                technical_note=rec.technical_note,
                device_model=DeviceModelSummaryPayload.model_validate(models_map[rec.model_id]),
            )
            for rec in new_records
        ]
        all_compatibilities = [
            cls._serialize_compatibility(item)
            for item in PartRepository.list_compatibilities(session, part_id)
        ]
        return PartCompatibilityAssignPayload(
            part_id=part.part_id,
            part_code=part.part_code,
            part_name=part.part_name,
            created_count=len(added_items),
            added_items=added_items,
            items=all_compatibilities,
            total=len(all_compatibilities),
        )

    @classmethod
    def delete_compatibility(
        cls,
        session: Session,
        *,
        part_id: str,
        model_id: str | None = None,
        compatibility_id: str | None = None,
        actor: User,
    ) -> PartCompatibilityDeletePayload:
        """Xóa ánh xạ tương thích linh kiện - dòng máy theo model_id hoặc compatibility_id."""
        cleaned_model_id = model_id.strip() if model_id is not None and model_id.strip() else None
        cleaned_compat_id = (
            compatibility_id.strip()
            if compatibility_id is not None and compatibility_id.strip()
            else None
        )
        if cleaned_model_id is None and cleaned_compat_id is None:
            raise BadRequestError(
                "Cần truyền ít nhất 'model_id' hoặc 'compatibility_id' để gỡ tương thích",
                errors=[
                    {
                        "field": "model_id",
                        "message": "Thiếu tham số định danh ánh xạ cần xóa",
                        "type": "missing_compatibility_selector",
                    }
                ],
            )

        part = PartRepository.get_part_by_id(session, part_id)
        if part is None:
            raise cls._build_part_not_found_error(part_id)

        compatibility = PartRepository.get_compatibility_for_delete(
            session,
            part_id=part_id,
            model_id=cleaned_model_id,
            compatibility_id=cleaned_compat_id,
        )
        if compatibility is None:
            raise NotFoundError(
                "Không tìm thấy ánh xạ tương thích phù hợp để xóa",
                errors=[
                    {
                        "field": "model_id" if cleaned_model_id else "compatibility_id",
                        "message": "Linh kiện chưa được gán với dòng máy hoặc ID tương thích này",
                        "type": "compatibility_not_found",
                    }
                ],
            )

        removed_compat_id = compatibility.compatibility_id
        removed_model_id = compatibility.model_id
        audit_log = AuditLog(
            log_id=generate_uuid_str(),
            actor_id=actor.user_id,
            action="PART_COMPATIBILITY_REMOVE",
            entity_name="part_compatibilities",
            entity_id=removed_compat_id,
            payload_json={
                "part_id": part_id,
                "part_code": part.part_code,
                "compatibility_id": removed_compat_id,
                "model_id": removed_model_id,
            },
        )
        PartRepository.delete_compatibility(session, compatibility)
        PartRepository.add_audit_log(session, audit_log)
        session.commit()

        remaining = len(PartRepository.list_compatibilities(session, part_id))
        return PartCompatibilityDeletePayload(
            part_id=part_id,
            compatibility_id=removed_compat_id,
            model_id=removed_model_id,
            deleted=True,
            remaining_total=remaining,
        )

    @classmethod
    def get_device_replacements_by_imei(
        cls,
        session: Session,
        *,
        imei: str,
    ) -> DeviceReplacementsByImeiPayload:
        """Tra cứu lịch sử thay thế linh kiện theo IMEI 15 số (không trả PII khách hàng)."""
        cleaned_imei = imei.strip()
        if not IMEI_PATTERN.fullmatch(cleaned_imei):
            raise BadRequestError(
                "IMEI tra cứu phải gồm đúng 15 chữ số ASCII (0-9)",
                errors=[
                    {
                        "field": "imei",
                        "message": "Định dạng IMEI không hợp lệ",
                        "type": "invalid_imei_format",
                    }
                ],
            )

        devices = PartRepository.list_devices_by_imei(session, cleaned_imei)
        if not devices:
            raise NotFoundError(
                f"Không tìm thấy thiết bị nào mang IMEI '{cleaned_imei}' trong hệ thống",
                errors=[
                    {
                        "field": "imei",
                        "message": "Chưa có hồ sơ tiếp nhận nào gắn với IMEI này",
                        "type": "device_imei_not_found",
                    }
                ],
            )

        device_ids = [dev.device_id for dev in devices]
        replacements = PartRepository.list_replacements_by_device_ids(session, device_ids)

        sessions_payload = [
            DeviceImeiSessionSummaryPayload(
                device_id=dev.device_id,
                receipt_code=dev.receipt_code,
                status=DeviceStatus(dev.status),
                imei_1=dev.imei_1,
                imei_2=dev.imei_2,
                serial_number=dev.serial_number,
                color=dev.color,
                device_model=DeviceModelSummaryPayload.model_validate(dev.device_model),
                created_at=dev.created_at,
            )
            for dev in devices
        ]

        items_payload: list[DeviceReplacementByImeiItemPayload] = []
        total_cost = Decimal("0.00")
        completed_count = 0
        pending_count = 0

        for rep in replacements:
            line_total = (rep.unit_cost_snapshot * rep.quantity).quantize(Decimal("0.01"))
            total_cost += line_total
            is_completed = rep.replaced_by is not None
            if is_completed:
                completed_count += 1
            else:
                pending_count += 1

            items_payload.append(
                DeviceReplacementByImeiItemPayload(
                    replacement_id=rep.replacement_id,
                    device_id=rep.device_id,
                    receipt_code=rep.device.receipt_code if rep.device else "",
                    device_status=DeviceStatus(rep.device.status)
                    if rep.device
                    else DeviceStatus(devices[0].status),
                    record_id=rep.record_id,
                    part_id=rep.part_id,
                    part_code=rep.spare_part.part_code if rep.spare_part else rep.part_id,
                    part_name=rep.spare_part.part_name if rep.spare_part else rep.part_id,
                    part_category=rep.spare_part.category if rep.spare_part else None,
                    criteria_id=rep.criteria_id,
                    quantity=rep.quantity,
                    unit_cost_snapshot=rep.unit_cost_snapshot,
                    line_total_cost=line_total,
                    approved_by=rep.approved_by,
                    approved_by_name=rep.approver.full_name if rep.approver else None,
                    replaced_by=rep.replaced_by,
                    replaced_by_name=rep.replacer.full_name if rep.replacer else None,
                    is_completed=is_completed,
                    replaced_at=rep.replaced_at,
                )
            )

        latest_device = devices[0]
        return DeviceReplacementsByImeiPayload(
            matched_imei=cleaned_imei,
            latest_device_id=latest_device.device_id,
            latest_receipt_code=latest_device.receipt_code,
            latest_status=DeviceStatus(latest_device.status),
            device_model=DeviceModelSummaryPayload.model_validate(latest_device.device_model),
            matched_device_count=len(devices),
            device_sessions=sessions_payload,
            total_replacements=len(items_payload),
            completed_replacements=completed_count,
            pending_replacements=pending_count,
            total_replacement_cost=total_cost.quantize(Decimal("0.01")),
            items=items_payload,
        )
