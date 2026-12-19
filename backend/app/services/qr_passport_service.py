import base64
import io
import re
import secrets
from datetime import date
from typing import Any, Literal

import qrcode
from qrcode.constants import ERROR_CORRECT_M
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.exceptions import ConflictError, NotFoundError
from app.models import (
    AuditLog,
    Device,
    DeviceImage,
    DeviceStatus,
    DeviceType,
    ImageType,
    InspectionDetail,
    InspectionRecord,
    InspectionResultStatus,
    OverallGrade,
    ReplacementHistory,
    User,
    UserRole,
    WarrantyTicketStatus,
)
from app.models.common import generate_uuid_str
from app.repositories import DeviceRepository
from app.schemas.qr_passport import (
    DeviceQrLabelPayload,
    MarkDeviceReadyPayload,
    MarkDeviceReadyRequest,
    PublicTraceCriteriaItemPayload,
    PublicTraceDeviceInfoPayload,
    PublicTraceImageItemPayload,
    PublicTraceInspectionSummaryPayload,
    PublicTracePayload,
    PublicTraceReplacementItemPayload,
    PublicTraceWarrantyHistoryItemPayload,
    PublicTraceWarrantyPayload,
)
from app.services.inspection_pricing_service import InspectionPricingService
from app.services.privacy import mask_sensitive_tail

QR_TOKEN_BYTE_LENGTH = 32
QR_TOKEN_HEX_LENGTH = QR_TOKEN_BYTE_LENGTH * 2
QR_TOKEN_PATTERN = re.compile(r"^[0-9a-f]{64}$")
MAX_QR_TOKEN_GENERATION_ATTEMPTS = 5

POST_LOCK_DEVICE_STATUSES: frozenset[str] = frozenset(
    {
        DeviceStatus.LOCKED.value,
        DeviceStatus.READY_FOR_SALE.value,
        DeviceStatus.SOLD.value,
        DeviceStatus.IN_WARRANTY.value,
    }
)

FOUR_ANGLE_IMAGE_ORDER: tuple[ImageType, ...] = (
    ImageType.FRONT,
    ImageType.BACK,
    ImageType.LEFT_EDGE,
    ImageType.RIGHT_EDGE,
)

_PUBLIC_FORBIDDEN_SPEC_KEYS: frozenset[str] = frozenset(
    {
        "full_name",
        "phone_number",
        "cccd_number",
        "address",
        "seller_id",
        "buyer_id",
        "seller",
        "buyer",
        "customer_id",
        "email",
    }
)

_OPEN_WARRANTY_STATUSES: frozenset[str] = frozenset(
    {
        WarrantyTicketStatus.RECEIVED.value,
        WarrantyTicketStatus.DIAGNOSING.value,
        WarrantyTicketStatus.REPAIRING.value,
    }
)

PUBLIC_PRIVACY_COMMITMENT = (
    "Hồ sơ công khai đã ẩn toàn bộ thông tin cá nhân của chủ sở hữu trước đây và người mua."
)


class QRPassportService:
    """Dịch vụ quản lý token QR 64 ký tự, render ảnh tem QR (BE-025) & tra cứu DPP (BE-026)."""

    @staticmethod
    def generate_token() -> str:
        """Sinh token 64 ký tự hex (256-bit entropy) dùng secrets.token_hex(32)."""
        return secrets.token_hex(QR_TOKEN_BYTE_LENGTH)

    @staticmethod
    def is_valid_token_format(token: str | None) -> bool:
        """Kiểm tra token QR có đúng định dạng 64 ký tự hex chữ thường hay không."""
        return bool(token is not None and QR_TOKEN_PATTERN.fullmatch(token))

    @staticmethod
    def build_public_trace_url(qr_code: str) -> str:
        """Dựng đường dẫn trang Hộ chiếu Sản phẩm Số công khai (/trace/{qr_code})."""
        base = settings.PUBLIC_TRACE_BASE_URL.rstrip("/")
        return f"{base}/{qr_code}"

    @staticmethod
    def render_qr_png_bytes(content: str) -> bytes:
        """Render ảnh QR chuẩn định dạng PNG từ chuỗi URL bằng thư viện qrcode."""
        qr = qrcode.QRCode(
            version=None,
            error_correction=ERROR_CORRECT_M,
            box_size=8,
            border=2,
        )
        qr.add_data(content)
        qr.make(fit=True)
        image = qr.make_image(fill_color="#0F172A", back_color="#FFFFFF")
        buffer = io.BytesIO()
        image.save(buffer, format="PNG")
        return buffer.getvalue()

    @classmethod
    def assign_unique_token(cls, session: Session, device: Device) -> str:
        """Gán token QR 64 ký tự duy nhất cho thiết bị; giữ nguyên token nếu đã hợp lệ."""
        if cls.is_valid_token_format(device.qr_code):
            assert device.qr_code is not None
            return device.qr_code

        for _ in range(MAX_QR_TOKEN_GENERATION_ATTEMPTS):
            candidate = cls.generate_token()
            if not DeviceRepository.exists_by_qr_code(session, candidate):
                device.qr_code = candidate
                return candidate

        raise ConflictError(
            "Không thể khởi tạo mã QR Passport duy nhất sau nhiều lần thử; vui lòng thử lại",
            errors=[
                {
                    "field": "qr_code",
                    "message": "Xung đột sinh token QR 64 ký tự ngẫu nhiên (BR-06)",
                    "type": "qr_token_generation_conflict",
                }
            ],
        )

    @classmethod
    def get_device_qr_label(
        cls,
        session: Session,
        *,
        device_id: str,
        actor: User | None = None,
    ) -> DeviceQrLabelPayload:
        """Xuất dữ liệu & ảnh tem QR PNG chỉ đọc (TR-06), tuyệt đối không đổi trạng thái DB."""
        device = DeviceRepository.get_device_for_qr_label(session, device_id)
        if device is None:
            raise NotFoundError(
                f"Không tìm thấy thiết bị '{device_id}'",
                errors=[
                    {
                        "field": "device_id",
                        "message": "Hồ sơ thiết bị không tồn tại",
                        "type": "device_not_found",
                    }
                ],
            )

        locked_record = DeviceRepository.get_latest_locked_inspection_for_device(
            session,
            device.device_id,
            with_details=False,
        )
        if (
            device.status not in POST_LOCK_DEVICE_STATUSES
            or locked_record is None
            or locked_record.locked_at is None
            or not cls.is_valid_token_format(device.qr_code)
        ):
            raise ConflictError(
                "Phiếu kiểm định chưa được duyệt khóa; chỉ có thể xem hoặc in tem QR "
                "sau khi Quản trị viên khóa bất biến hồ sơ",
                errors=[
                    {
                        "field": "status",
                        "message": (
                            f"Thiết bị đang ở trạng thái '{device.status}', "
                            "chưa đủ điều kiện xuất tem QR (TR-06)"
                        ),
                        "type": "inspection_not_locked_for_qr",
                    }
                ],
            )

        assert device.qr_code is not None
        public_trace_url = cls.build_public_trace_url(device.qr_code)
        png_bytes = cls.render_qr_png_bytes(public_trace_url)
        b64_png = base64.b64encode(png_bytes).decode("ascii")
        grade = OverallGrade(locked_record.overall_grade)

        actor_can_mark_ready = actor is None or actor.role in (
            UserRole.SALESPERSON.value,
            UserRole.ADMIN.value,
        )
        return DeviceQrLabelPayload(
            device_id=device.device_id,
            receipt_code=device.receipt_code,
            status=DeviceStatus(device.status),
            device_type=DeviceType(device.device_model.device_type),
            brand=device.device_model.brand,
            model_name=device.device_model.model_name,
            storage_capacity=device.device_model.storage_capacity,
            color=device.color,
            masked_imei=mask_sensitive_tail(device.imei_1, keep_last=4) or "****",
            overall_score=locked_record.overall_score,
            overall_grade=grade,
            final_retail_price=locked_record.final_retail_price,
            recommended_warranty_months=InspectionPricingService.recommended_warranty_months(grade),
            locked_at=locked_record.locked_at,
            qr_code=device.qr_code,
            public_trace_url=public_trace_url,
            qr_image_mime_type="image/png",
            qr_image_base64=b64_png,
            qr_image_data_url=f"data:image/png;base64,{b64_png}",
            can_mark_ready=actor_can_mark_ready and device.status == DeviceStatus.LOCKED.value,
            is_reprint=device.status != DeviceStatus.LOCKED.value,
        )

    @classmethod
    def mark_device_ready(
        cls,
        session: Session,
        *,
        device_id: str,
        payload: MarkDeviceReadyRequest,
        actor: User,
    ) -> MarkDeviceReadyPayload:
        """Xác nhận đã in & dán tem QR, chuyển nguyên tử LOCKED -> READY_FOR_SALE (TR-06)."""
        device = DeviceRepository.get_device_for_update(session, device_id)
        if device is None:
            session.rollback()
            raise NotFoundError(
                f"Không tìm thấy thiết bị '{device_id}'",
                errors=[
                    {
                        "field": "device_id",
                        "message": "Hồ sơ thiết bị không tồn tại",
                        "type": "device_not_found",
                    }
                ],
            )

        if device.status == DeviceStatus.READY_FOR_SALE.value:
            session.rollback()
            raise ConflictError(
                f"Thiết bị '{device.receipt_code}' đã được xác nhận dán tem "
                "và sẵn sàng bán trước đó",
                errors=[
                    {
                        "field": "status",
                        "message": "Thiết bị đã ở trạng thái READY_FOR_SALE (TR-06)",
                        "type": "device_already_ready_for_sale",
                    }
                ],
            )

        if device.status in (DeviceStatus.SOLD.value, DeviceStatus.IN_WARRANTY.value):
            current_status = device.status
            session.rollback()
            raise ConflictError(
                f"Thiết bị '{device.receipt_code}' đã được xuất bán ({current_status}), "
                "không thể chuyển sang trạng thái sẵn sàng bán",
                errors=[
                    {
                        "field": "status",
                        "message": (
                            f"Chuyển trạng thái từ '{current_status}' sang READY_FOR_SALE "
                            "vi phạm BR-02"
                        ),
                        "type": "invalid_device_status_for_mark_ready",
                    }
                ],
            )

        if device.status != DeviceStatus.LOCKED.value:
            current_status = device.status
            session.rollback()
            raise ConflictError(
                "Phiếu kiểm định chưa được duyệt khóa; chỉ thiết bị ở trạng thái LOCKED "
                "mới có thể xác nhận đã dán tem sẵn sàng bán",
                errors=[
                    {
                        "field": "status",
                        "message": (
                            f"Trạng thái hiện tại là '{current_status}', "
                            "yêu cầu LOCKED trước khi đánh dấu READY_FOR_SALE (BR-02, TR-06)"
                        ),
                        "type": "inspection_not_locked_for_mark_ready",
                    }
                ],
            )

        locked_record = DeviceRepository.get_latest_locked_inspection_for_device(
            session,
            device.device_id,
            with_details=False,
        )
        if locked_record is None or not cls.is_valid_token_format(device.qr_code):
            session.rollback()
            raise ConflictError(
                "Phiếu kiểm định chưa được duyệt khóa hoặc thiết bị chưa có mã QR hợp lệ",
                errors=[
                    {
                        "field": "qr_code",
                        "message": "Thiếu phiếu đã khóa bất biến hoặc token QR 64 ký tự (BR-06)",
                        "type": "missing_locked_record_or_qr",
                    }
                ],
            )

        assert device.qr_code is not None
        previous_status = DeviceStatus(device.status)
        device.status = DeviceStatus.READY_FOR_SALE.value
        device.updated_at = func.current_timestamp()

        audit_log = AuditLog(
            log_id=generate_uuid_str(),
            actor_id=actor.user_id,
            action="DEVICE_MARK_READY",
            entity_name="devices",
            entity_id=device.device_id,
            payload_json={
                "device_id": device.device_id,
                "receipt_code": device.receipt_code,
                "from_status": previous_status.value,
                "to_status": DeviceStatus.READY_FOR_SALE.value,
                "qr_code": device.qr_code,
                "note": payload.note,
            },
        )
        DeviceRepository.add_audit_log(session, audit_log)
        session.commit()
        session.refresh(device)
        session.refresh(audit_log)

        return MarkDeviceReadyPayload(
            device_id=device.device_id,
            receipt_code=device.receipt_code,
            previous_status=previous_status,
            status=DeviceStatus(device.status),
            qr_code=device.qr_code,
            public_trace_url=cls.build_public_trace_url(device.qr_code),
            marked_by=actor.user_id,
            marked_by_name=actor.full_name,
            marked_at=audit_log.created_at,
            note=payload.note,
            next_step_hint=(
                "Thiết bị đã dán tem QR và chuyển sang trạng thái sẵn sàng bán; "
                "Nhân viên bán hàng có thể lập hóa đơn bán lẻ cho khách hàng"
            ),
        )

    @classmethod
    def _sanitize_public_specs(cls, specs_json: dict[str, Any] | None) -> dict[str, Any] | None:
        """Lọc sạch các khóa nhạy cảm PII phòng hờ nếu specs_json chứa trường bất thường."""
        if not isinstance(specs_json, dict):
            return None
        cleaned: dict[str, Any] = {}
        for key, value in specs_json.items():
            if str(key).strip().lower() in _PUBLIC_FORBIDDEN_SPEC_KEYS:
                continue
            if isinstance(value, dict):
                nested = cls._sanitize_public_specs(value)
                if nested:
                    cleaned[key] = nested
            else:
                cleaned[key] = value
        return cleaned or None

    @staticmethod
    def _resolve_battery_summary(
        details_by_criteria: dict[str, InspectionDetail],
        replacements_by_criteria: dict[str, ReplacementHistory],
    ) -> tuple[Literal["REPLACED_NEW", "ORIGINAL_GOOD", "DEGRADED"], bool, str]:
        """Tổng hợp tình trạng pin thực tế ưu tiên hiển thị đầu trang DPP (Khảo sát n=54)."""
        battery_rep = replacements_by_criteria.get("CK08")
        if battery_rep is not None and battery_rep.replaced_by is not None:
            part_name = battery_rep.spare_part.part_name if battery_rep.spare_part else "Pin mới"
            return (
                "REPLACED_NEW",
                True,
                f"100% ({part_name} mới đã thay thế và kiểm tra ổn định)",
            )

        ck08 = details_by_criteria.get("CK08")
        if ck08 is None:
            return (
                "ORIGINAL_GOOD",
                False,
                "Đã kiểm tra đạt chuẩn kỹ thuật trước khi niêm yết",
            )

        note_text = ck08.note.strip() if ck08.note else ""
        if ck08.result_status == InspectionResultStatus.PASS.value:
            return (
                "ORIGINAL_GOOD",
                False,
                note_text or "Pin nguyên bản đạt chuẩn xuất xưởng, hoạt động ổn định",
            )

        return (
            "DEGRADED",
            False,
            note_text or "Pin nguyên bản có hao mòn nhẹ theo thời gian sử dụng",
        )

    @staticmethod
    def _select_four_angle_public_images(
        images: list[DeviceImage],
    ) -> list[PublicTraceImageItemPayload]:
        """Lấy ảnh mới nhất cho mỗi góc trong 4 góc chuẩn FRONT/BACK/LEFT_EDGE/RIGHT_EDGE."""
        latest_by_type: dict[str, DeviceImage] = {}
        for img in sorted(images, key=lambda item: (item.created_at, item.image_id)):
            latest_by_type[img.image_type] = img

        result: list[PublicTraceImageItemPayload] = []
        for angle in FOUR_ANGLE_IMAGE_ORDER:
            matched = latest_by_type.get(angle.value)
            if matched is not None:
                result.append(
                    PublicTraceImageItemPayload(
                        image_type=angle,
                        image_url=matched.image_url,
                        captured_at=matched.created_at,
                    )
                )
        return result

    @staticmethod
    def _build_public_warranty(
        device: Device,
        recommended_warranty_months: int | None,
    ) -> PublicTraceWarrantyPayload:
        """Tổng hợp thông tin bảo hành điện tử công khai (tuyệt đối không lộ PII người mua)."""
        invoice = device.sales_invoice
        if invoice is None:
            return PublicTraceWarrantyPayload(
                status="NOT_ACTIVATED",
                warranty_months=recommended_warranty_months,
                start_date=None,
                end_date=None,
                repair_count=0,
                warranty_history=[],
            )

        sorted_tickets = sorted(
            device.warranty_tickets,
            key=lambda wt: (wt.created_at, wt.ticket_id),
            reverse=True,
        )
        has_open_ticket = any(wt.ticket_status in _OPEN_WARRANTY_STATUSES for wt in sorted_tickets)
        today = date.today()
        if device.status == DeviceStatus.IN_WARRANTY.value or has_open_ticket:
            warranty_status: Literal["NOT_ACTIVATED", "ACTIVE", "EXPIRED", "IN_WARRANTY"] = (
                "IN_WARRANTY"
            )
        elif today <= invoice.warranty_end_date:
            warranty_status = "ACTIVE"
        else:
            warranty_status = "EXPIRED"

        history_items = [
            PublicTraceWarrantyHistoryItemPayload(
                ticket_status=WarrantyTicketStatus(wt.ticket_status),
                issue_summary=wt.issue_description,
                resolution_note=wt.resolution_note,
                created_at=wt.created_at,
                closed_at=wt.closed_at,
            )
            for wt in sorted_tickets
        ]
        return PublicTraceWarrantyPayload(
            status=warranty_status,
            warranty_months=invoice.warranty_months,
            start_date=invoice.warranty_start_date,
            end_date=invoice.warranty_end_date,
            repair_count=len(sorted_tickets),
            warranty_history=history_items,
        )

    @classmethod
    def get_public_trace_passport(
        cls,
        session: Session,
        *,
        qr_code: str,
    ) -> PublicTracePayload:
        """Truy xuất Hộ chiếu Sản phẩm Số công khai cho khách hàng — 0 PII (BR-06, BE-026)."""
        normalized_token = qr_code.strip()
        if not cls.is_valid_token_format(normalized_token):
            raise NotFoundError(
                "Không tìm thấy hồ sơ thiết bị hợp lệ",
                errors=[
                    {
                        "field": "qr_code",
                        "message": "Mã QR không tồn tại hoặc không đúng định dạng hợp lệ",
                        "type": "public_trace_not_found",
                    }
                ],
            )

        device = DeviceRepository.get_public_trace_device_by_qr_code(session, normalized_token)
        if device is None or device.status not in POST_LOCK_DEVICE_STATUSES:
            raise NotFoundError(
                "Không tìm thấy hồ sơ thiết bị hợp lệ",
                errors=[
                    {
                        "field": "qr_code",
                        "message": "Không tìm thấy hồ sơ thiết bị đã được khóa công khai",
                        "type": "public_trace_not_found",
                    }
                ],
            )

        locked_record: InspectionRecord | None = (
            DeviceRepository.get_latest_locked_inspection_for_device(
                session,
                device.device_id,
                with_details=True,
            )
        )
        if locked_record is None or locked_record.locked_at is None:
            raise NotFoundError(
                "Không tìm thấy hồ sơ thiết bị hợp lệ",
                errors=[
                    {
                        "field": "qr_code",
                        "message": "Thiết bị chưa có hồ sơ kiểm định khóa bất biến",
                        "type": "public_trace_not_found",
                    }
                ],
            )

        sorted_details = sorted(
            locked_record.details,
            key=lambda det: (
                det.criterion.display_order if det.criterion else 999,
                det.criteria_id,
            ),
        )
        details_by_criteria = {det.criteria_id: det for det in sorted_details}
        criteria_name_by_id = {
            det.criteria_id: (det.criterion.criteria_name if det.criterion else None)
            for det in sorted_details
        }

        sorted_replacements = sorted(
            locked_record.replacement_histories,
            key=lambda rep: (rep.replaced_at, rep.replacement_id),
        )
        replacements_by_criteria: dict[str, ReplacementHistory] = {}
        replaced_criteria_ids: set[str] = set()
        public_replacements: list[PublicTraceReplacementItemPayload] = []
        for rep in sorted_replacements:
            if rep.criteria_id:
                replacements_by_criteria[rep.criteria_id] = rep
                if rep.replaced_by is not None:
                    replaced_criteria_ids.add(rep.criteria_id)
            public_replacements.append(
                PublicTraceReplacementItemPayload(
                    criteria_id=rep.criteria_id,
                    criteria_name=(
                        criteria_name_by_id.get(rep.criteria_id) if rep.criteria_id else None
                    ),
                    part_category=rep.spare_part.category if rep.spare_part else None,
                    part_name=rep.spare_part.part_name if rep.spare_part else "Linh kiện thay thế",
                    quantity=rep.quantity,
                    replaced_at=rep.replaced_at,
                )
            )

        battery_status, battery_replaced, battery_health_note = cls._resolve_battery_summary(
            details_by_criteria=details_by_criteria,
            replacements_by_criteria=replacements_by_criteria,
        )

        passed_count = 0
        degraded_count = 0
        replaced_count = 0
        public_details: list[PublicTraceCriteriaItemPayload] = []
        for det in sorted_details:
            was_replaced = det.criteria_id in replaced_criteria_ids
            if was_replaced:
                replaced_count += 1
            elif det.result_status == InspectionResultStatus.PASS.value:
                passed_count += 1
            else:
                degraded_count += 1

            public_details.append(
                PublicTraceCriteriaItemPayload(
                    display_order=det.criterion.display_order if det.criterion else 999,
                    group_name=det.criterion.group_name if det.criterion else "Kiểm tra kỹ thuật",
                    criteria_name=(
                        det.criterion.criteria_name if det.criterion else "Hạng mục kỹ thuật"
                    ),
                    pass_standard=det.criterion.pass_standard if det.criterion else "",
                    result_status=InspectionResultStatus(det.result_status),
                    deducted_points=0 if was_replaced else det.deducted_points,
                    was_replaced=was_replaced,
                    note=det.note,
                    evidence_image_url=det.evidence_image_url,
                )
            )

        grade = OverallGrade(locked_record.overall_grade)
        recommended_warranty_months = InspectionPricingService.recommended_warranty_months(grade)

        return PublicTracePayload(
            qr_code=normalized_token,
            device_status=DeviceStatus(device.status),
            device_info=PublicTraceDeviceInfoPayload(
                device_type=DeviceType(device.device_model.device_type),
                brand=device.device_model.brand,
                model_name=device.device_model.model_name,
                storage_capacity=device.device_model.storage_capacity,
                color=device.color,
                masked_imei=mask_sensitive_tail(device.imei_1, keep_last=4) or "****",
                accessories_note=device.accessories_note,
                specs_json=cls._sanitize_public_specs(device.specs_json),
            ),
            inspection_summary=PublicTraceInspectionSummaryPayload(
                overall_score=locked_record.overall_score,
                overall_grade=grade,
                is_locked=locked_record.is_locked,
                locked_at=locked_record.locked_at,
                final_retail_price=locked_record.final_retail_price,
                recommended_warranty_months=recommended_warranty_months,
                battery_status=battery_status,
                battery_replaced=battery_replaced,
                battery_health_note=battery_health_note,
                passed_criteria_count=passed_count,
                degraded_criteria_count=degraded_count,
                replaced_criteria_count=replaced_count,
                total_criteria_count=len(public_details),
            ),
            replacement_history=public_replacements,
            electronic_warranty=cls._build_public_warranty(
                device=device,
                recommended_warranty_months=recommended_warranty_months,
            ),
            inspection_details=public_details,
            device_images=cls._select_four_angle_public_images(device.images),
            privacy_commitment=PUBLIC_PRIVACY_COMMITMENT,
        )
