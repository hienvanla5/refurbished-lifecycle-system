from collections.abc import Sequence
from decimal import ROUND_HALF_UP, Decimal
from typing import Literal

from sqlalchemy import func
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.exceptions import BadRequestError, ConflictError, NotFoundError
from app.models import (
    AuditLog,
    Device,
    DeviceModel,
    DeviceStatus,
    InspectionCriterion,
    InspectionDetail,
    InspectionRecord,
    InspectionResultStatus,
    OverallGrade,
    ReplacementHistory,
    SparePart,
    User,
    UserRole,
)
from app.models.common import generate_uuid_str
from app.repositories import DeviceRepository, InspectionRepository
from app.schemas.device import DeviceModelSummaryPayload
from app.schemas.inspection import (
    ApprovedReplacementItemPayload,
    ApprovePartItemOverride,
    ApprovePartsPayload,
    ApprovePartsRequest,
    CompleteRefurbishPayload,
    CompleteRefurbishRequest,
    InspectionDetailItemPayload,
    InspectionRecordPayload,
    InspectionSubmitRequest,
    LockInspectionPayload,
    LockInspectionRequest,
    RefurbishedReplacementItemPayload,
    SellerDecisionPayload,
    SellerDecisionRequest,
    SuggestedPartSummaryPayload,
)
from app.services.inspection_pricing_service import (
    CRITICAL_CRITERIA_IDS,
    REJECTED_BELOW_SCORE,
    CriterionRuleBound,
    InspectionPricingService,
    ScoringItemInput,
)
from app.services.qr_passport_service import (
    MAX_QR_TOKEN_GENERATION_ATTEMPTS,
    QRPassportService,
)


class InspectionService:
    """Xử lý nghiệp vụ kiểm định BM-02, suggested_part_id, idempotency & Cổng 1 (BE-020)."""

    @staticmethod
    def _extract_pg_constraint_name(exc: IntegrityError) -> str:
        orig = exc.orig
        diag = getattr(orig, "diag", None)
        constraint_name = getattr(diag, "constraint_name", None)
        return str(constraint_name or "")

    @staticmethod
    def _serialize_detail(detail: InspectionDetail) -> InspectionDetailItemPayload:
        criterion = detail.criterion
        part = detail.suggested_part
        part_payload = (
            SuggestedPartSummaryPayload(
                part_id=part.part_id,
                part_code=part.part_code,
                part_name=part.part_name,
                category=part.category,
                unit_price=part.unit_price,
                stock_quantity=part.stock_quantity,
                is_out_of_stock=part.stock_quantity == 0,
            )
            if part is not None
            else None
        )
        return InspectionDetailItemPayload(
            detail_id=detail.detail_id,
            criteria_id=detail.criteria_id,
            group_name=criterion.group_name if criterion else "",
            criteria_name=criterion.criteria_name if criterion else detail.criteria_id,
            pass_standard=criterion.pass_standard if criterion else "",
            min_deduction=criterion.min_deduction if criterion else 0,
            max_deduction=criterion.max_deduction if criterion else 0,
            is_critical=criterion.is_critical if criterion else False,
            display_order=criterion.display_order if criterion else 0,
            result_status=InspectionResultStatus(detail.result_status),
            deducted_points=detail.deducted_points,
            suggested_part_id=detail.suggested_part_id,
            suggested_part=part_payload,
            note=detail.note,
            evidence_image_url=detail.evidence_image_url,
        )

    @classmethod
    def _serialize_record(
        cls,
        record: InspectionRecord,
        *,
        is_idempotent_replay: bool = False,
    ) -> InspectionRecordPayload:
        sorted_details = sorted(
            record.details,
            key=lambda det: (
                det.criterion.display_order if det.criterion else 999,
                det.criteria_id,
            ),
        )
        grade = OverallGrade(record.overall_grade)
        is_rejected = grade == OverallGrade.REJECTED
        replacements = list(record.replacement_histories)
        total_replacements = len(replacements)
        completed_replacements = sum(1 for rep in replacements if rep.replaced_by is not None)
        pending_replacements = total_replacements - completed_replacements
        is_refurbish_completed = total_replacements > 0 and pending_replacements == 0

        replacements_by_criteria: dict[str, list[ReplacementHistory]] = {}
        for rep in replacements:
            if rep.criteria_id is not None:
                replacements_by_criteria.setdefault(rep.criteria_id, []).append(rep)
        replaced_criteria = {
            cid
            for cid, rows in replacements_by_criteria.items()
            if rows and all(row.replaced_by is not None for row in rows)
        }
        pending_fail_replace = {
            det.criteria_id
            for det in sorted_details
            if det.result_status == InspectionResultStatus.FAIL_REPLACE.value
        } - replaced_criteria
        requires_refurbish = (not is_rejected) and bool(pending_fail_replace)

        rejected_reasons: list[str] = []
        if is_rejected:
            if record.overall_score < REJECTED_BELOW_SCORE:
                rejected_reasons.append(
                    f"Tổng điểm kiểm định ({record.overall_score}) thấp hơn ngưỡng "
                    f"{REJECTED_BELOW_SCORE}"
                )
            critical_failed = sorted(
                det.criteria_id
                for det in sorted_details
                if det.result_status == InspectionResultStatus.FAIL_REPLACE.value
                and (
                    (det.criterion is not None and det.criterion.is_critical)
                    or det.criteria_id in CRITICAL_CRITERIA_IDS
                )
            )
            if critical_failed:
                rejected_reasons.append(
                    f"Hạng mục điểm liệt {', '.join(critical_failed)} ở mức FAIL_REPLACE"
                )

        device = record.device
        assert device is not None
        device_status = DeviceStatus(device.status)
        ready_for_lock = (
            (not record.is_locked)
            and (not is_rejected)
            and (record.seller_agreed is True)
            and (
                (device_status == DeviceStatus.WAITING_APPROVAL and not requires_refurbish)
                or (device_status == DeviceStatus.REFURBISHING and is_refurbish_completed)
            )
        )
        device_model: DeviceModel = device.device_model
        return InspectionRecordPayload(
            record_id=record.record_id,
            device_id=record.device_id,
            receipt_code=device.receipt_code,
            imei_1=device.imei_1,
            device_status=device_status,
            device_model=DeviceModelSummaryPayload.model_validate(device_model),
            technician_id=record.technician_id,
            technician_name=record.technician.full_name if record.technician else None,
            approved_by=record.approved_by,
            approved_by_name=record.approver.full_name if record.approver else None,
            client_offline_id=record.client_offline_id,
            overall_score=record.overall_score,
            overall_grade=grade,
            total_replacement_cost=record.total_replacement_cost,
            suggested_price=record.suggested_price,
            final_retail_price=record.final_retail_price,
            seller_agreed=record.seller_agreed,
            is_locked=record.is_locked,
            locked_at=record.locked_at,
            created_at=record.created_at,
            is_rejected=is_rejected,
            requires_refurbish=requires_refurbish,
            total_replacements=total_replacements,
            completed_replacements=completed_replacements,
            pending_replacements=pending_replacements,
            is_refurbish_completed=is_refurbish_completed,
            ready_for_lock=ready_for_lock,
            recommended_warranty_months=InspectionPricingService.recommended_warranty_months(grade),
            rejected_reasons=rejected_reasons,
            is_idempotent_replay=is_idempotent_replay,
            details=[cls._serialize_detail(det) for det in sorted_details],
        )

    @classmethod
    def _handle_idempotent_lookup(
        cls,
        session: Session,
        *,
        client_offline_id: str,
        requested_device_id: str,
    ) -> InspectionRecordPayload | None:
        existing = InspectionRepository.get_record_by_client_offline_id(
            session,
            client_offline_id,
        )
        if existing is None:
            return None
        if existing.device_id != requested_device_id:
            raise ConflictError(
                f"Mã đồng bộ ngoại tuyến '{client_offline_id}' đã gắn với thiết bị khác",
                errors=[
                    {
                        "field": "client_offline_id",
                        "message": "Không thể dùng lại client_offline_id cho thiết bị khác (TR-03)",
                        "type": "client_offline_id_device_mismatch",
                    }
                ],
            )
        return cls._serialize_record(existing, is_idempotent_replay=True)

    @staticmethod
    def _ensure_device_ready_for_submit(
        session: Session,
        *,
        device: Device | None,
        device_id: str,
        actor: User,
    ) -> Device:
        if device is None:
            session.rollback()
            raise NotFoundError(
                f"Không tìm thấy thiết bị '{device_id}' để lưu phiếu kiểm định",
                errors=[
                    {
                        "field": "device_id",
                        "message": "Thiết bị không tồn tại",
                        "type": "device_not_found",
                    }
                ],
            )

        if device.status != DeviceStatus.INSPECTING.value:
            current_status = device.status
            session.rollback()
            raise ConflictError(
                f"Thiết bị '{device.receipt_code}' đang ở trạng thái '{current_status}', "
                "cần ở trạng thái INSPECTING mới có thể nộp phiếu kiểm định",
                errors=[
                    {
                        "field": "status",
                        "message": (
                            f"Trạng thái '{current_status}' không hợp lệ để nộp phiếu BM-02 (TR-02)"
                        ),
                        "type": "invalid_device_status_for_inspection",
                    }
                ],
            )

        latest_start_log = DeviceRepository.get_latest_device_audit_log_by_action(
            session,
            device_id=device.device_id,
            action="START_INSPECTION",
        )
        if (
            latest_start_log is not None
            and latest_start_log.actor_id != actor.user_id
        ):
            holder_name = (
                latest_start_log.actor.full_name
                if latest_start_log.actor is not None
                else latest_start_log.actor_id
            )
            session.rollback()
            raise ConflictError(
                f"Thiết bị '{device.receipt_code}' đang được Kỹ thuật viên "
                f"'{holder_name}' nhận kiểm định",
                errors=[
                    {
                        "field": "device_id",
                        "message": "Chỉ kỹ thuật viên đã khóa nhận máy mới được nộp phiếu (TR-02)",
                        "type": "inspection_held_by_another_technician",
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
                f"Thiết bị '{device.receipt_code}' đã có phiếu kiểm định trước đó",
                errors=[
                    {
                        "field": "device_id",
                        "message": (
                            "Phiếu kiểm định của thiết bị đã tồn tại; hãy dùng lại đúng "
                            "client_offline_id nếu cần đồng bộ idempotent"
                        ),
                        "type": "inspection_already_submitted",
                    }
                ],
            )
        return device

    @staticmethod
    def _validate_and_load_suggested_parts(
        session: Session,
        *,
        payload: InspectionSubmitRequest,
    ) -> dict[str, SparePart]:
        part_ids: list[str] = []
        for item in payload.details:
            if item.suggested_part_id is not None:
                if item.result_status != InspectionResultStatus.FAIL_REPLACE:
                    raise BadRequestError(
                        f"Hạng mục '{item.criteria_id}' ở trạng thái '{item.result_status.value}' "
                        "không được gắn linh kiện đề xuất suggested_part_id",
                        errors=[
                            {
                                "field": "suggested_part_id",
                                "message": (
                                    "Chỉ hạng mục FAIL_REPLACE mới được gắn linh kiện đề xuất"
                                ),
                                "type": "suggested_part_only_for_fail_replace",
                            }
                        ],
                    )
                part_ids.append(item.suggested_part_id)

        unique_part_ids = list(dict.fromkeys(part_ids))
        parts_map = InspectionRepository.get_spare_parts_by_ids(session, unique_part_ids)
        missing_parts = [part_id for part_id in unique_part_ids if part_id not in parts_map]
        if missing_parts:
            raise NotFoundError(
                f"Không tìm thấy linh kiện đề xuất '{missing_parts[0]}' trong kho",
                errors=[
                    {
                        "field": "suggested_part_id",
                        "message": f"Linh kiện không tồn tại: {', '.join(missing_parts)}",
                        "type": "suggested_part_not_found",
                    }
                ],
            )
        return parts_map

    @classmethod
    def submit_inspection(
        cls,
        session: Session,
        *,
        payload: InspectionSubmitRequest,
        actor: User,
    ) -> tuple[InspectionRecordPayload, bool]:
        """Lưu phiếu kiểm định BM-02 đủ 25 mục, idempotent TR-03, chấm điểm & Cổng 1."""
        # 1. Kiểm tra idempotency trước kiểm tra trạng thái để retry sau Cổng 1 vẫn trả 200 OK
        if payload.client_offline_id is not None:
            replay = cls._handle_idempotent_lookup(
                session,
                client_offline_id=payload.client_offline_id,
                requested_device_id=payload.device_id,
            )
            if replay is not None:
                return replay, True

        # 2. Khóa thiết bị nguyên tử kiểm tra trạng thái INSPECTING & quyền thợ nhận máy
        locked_device = DeviceRepository.get_device_for_update(session, payload.device_id)
        device = cls._ensure_device_ready_for_submit(
            session,
            device=locked_device,
            device_id=payload.device_id,
            actor=actor,
        )

        # 3. Nạp danh mục 25 tiêu chí & kiểm tra linh kiện đề xuất
        criteria_rows: list[InspectionCriterion] = InspectionRepository.list_all_criteria(session)
        criteria_rules = {
            row.criteria_id: CriterionRuleBound(
                criteria_id=row.criteria_id,
                min_deduction=row.min_deduction,
                max_deduction=row.max_deduction,
                is_critical=row.is_critical,
            )
            for row in criteria_rows
        }
        try:
            parts_map = cls._validate_and_load_suggested_parts(session, payload=payload)

            scoring_inputs = [
                ScoringItemInput(
                    criteria_id=item.criteria_id,
                    result_status=item.result_status,
                    deducted_points=item.deducted_points,
                    is_critical=(
                        criteria_rules[item.criteria_id].is_critical
                        if item.criteria_id in criteria_rules
                        else False
                    ),
                    part_cost=(
                        parts_map[item.suggested_part_id].unit_price
                        if item.suggested_part_id is not None
                        else Decimal("0.00")
                    ),
                )
                for item in payload.details
            ]

            device_model = DeviceRepository.get_model_by_id(session, device.model_id)
            assert device_model is not None
            pricing = InspectionPricingService.evaluate(
                scoring_inputs,
                base_market_price=device_model.base_market_price,
                criteria_rules=criteria_rules,
                require_all_criteria=True,
            )
        except Exception:
            session.rollback()
            raise

        # 4. Lưu phiếu, 25 chi tiết & xử lý Cổng 1 (REJECTED -> RETURNED_TO_SELLER) trong 1 TX
        record_id = generate_uuid_str()
        record = InspectionRecord(
            record_id=record_id,
            device_id=device.device_id,
            technician_id=actor.user_id,
            client_offline_id=payload.client_offline_id,
            overall_score=pricing.overall_score,
            overall_grade=pricing.overall_grade.value,
            total_replacement_cost=pricing.total_replacement_cost,
            suggested_price=pricing.suggested_price,
            seller_agreed=None,
            is_locked=False,
        )
        detail_rows = [
            InspectionDetail(
                detail_id=generate_uuid_str(),
                record_id=record_id,
                criteria_id=item.criteria_id,
                result_status=item.result_status.value,
                deducted_points=item.deducted_points,
                suggested_part_id=item.suggested_part_id,
                note=item.note,
                evidence_image_url=item.evidence_image_url,
            )
            for item in payload.details
        ]

        if pricing.is_rejected:
            device.status = DeviceStatus.RETURNED_TO_SELLER.value

        submit_audit = AuditLog(
            log_id=generate_uuid_str(),
            actor_id=actor.user_id,
            action="INSPECTION_SUBMIT",
            entity_name="inspection_records",
            entity_id=record_id,
            payload_json={
                "device_id": device.device_id,
                "receipt_code": device.receipt_code,
                "client_offline_id": payload.client_offline_id,
                "overall_score": pricing.overall_score,
                "overall_grade": pricing.overall_grade.value,
                "total_replacement_cost": str(pricing.total_replacement_cost),
                "suggested_price": str(pricing.suggested_price),
                "gate1_rejected": pricing.is_rejected,
                "device_status": device.status,
            },
        )
        gate1_audit = (
            AuditLog(
                log_id=generate_uuid_str(),
                actor_id=actor.user_id,
                action="GATE1_REJECTED",
                entity_name="devices",
                entity_id=device.device_id,
                payload_json={
                    "record_id": record_id,
                    "receipt_code": device.receipt_code,
                    "previous_status": DeviceStatus.INSPECTING.value,
                    "new_status": DeviceStatus.RETURNED_TO_SELLER.value,
                    "overall_score": pricing.overall_score,
                    "overall_grade": OverallGrade.REJECTED.value,
                    "reasons": list(pricing.rejected_reasons),
                    "notify_roles": ["SALESPERSON", "ADMIN"],
                },
            )
            if pricing.is_rejected
            else None
        )

        try:
            with session.begin_nested():
                InspectionRepository.add_record(session, record)
                session.flush()
                InspectionRepository.add_details(session, detail_rows)
                InspectionRepository.add_audit_log(session, submit_audit)
                if gate1_audit is not None:
                    InspectionRepository.add_audit_log(session, gate1_audit)
                session.flush()
        except IntegrityError as exc:
            constraint_name = cls._extract_pg_constraint_name(exc).lower()
            error_text = str(exc.orig or exc).lower()
            combined = f"{constraint_name} {error_text}"
            session.rollback()
            if (
                payload.client_offline_id is not None
                and "uq_inspection_records_client_offline_id" in combined
            ):
                replay = cls._handle_idempotent_lookup(
                    session,
                    client_offline_id=payload.client_offline_id,
                    requested_device_id=payload.device_id,
                )
                if replay is not None:
                    return replay, True
            raise

        session.commit()
        created = InspectionRepository.get_record_by_id_with_details(session, record_id)
        assert created is not None
        return cls._serialize_record(created, is_idempotent_replay=False), False

    @classmethod
    def get_inspection_detail(
        cls,
        session: Session,
        *,
        record_id: str,
    ) -> InspectionRecordPayload:
        """Lấy chi tiết phiếu kiểm định BM-02 theo record_id cho mọi vai trò xác thực."""
        record = InspectionRepository.get_record_by_id_with_details(session, record_id)
        if record is None:
            raise NotFoundError(
                f"Không tìm thấy phiếu kiểm định '{record_id}'",
                errors=[
                    {
                        "field": "record_id",
                        "message": "Phiếu kiểm định không tồn tại",
                        "type": "inspection_record_not_found",
                    }
                ],
            )
        return cls._serialize_record(record, is_idempotent_replay=False)

    @classmethod
    def record_seller_decision(
        cls,
        session: Session,
        *,
        record_id: str,
        payload: SellerDecisionRequest,
        actor: User,
    ) -> SellerDecisionPayload:
        """Cổng 2: ghi seller_agreed; đồng ý -> WAITING_APPROVAL, từ chối -> RETURNED_TO_SELLER."""
        record = InspectionRepository.get_record_for_update(session, record_id)
        if record is None:
            session.rollback()
            raise NotFoundError(
                f"Không tìm thấy phiếu kiểm định '{record_id}'",
                errors=[
                    {
                        "field": "record_id",
                        "message": "Phiếu kiểm định không tồn tại",
                        "type": "inspection_record_not_found",
                    }
                ],
            )

        device = DeviceRepository.get_device_for_update(session, record.device_id)
        assert device is not None

        if record.is_locked:
            session.rollback()
            raise ConflictError(
                "Phiếu kiểm định đã được khóa bất biến (BR-04), không thể cập nhật Cổng 2",
                errors=[
                    {
                        "field": "is_locked",
                        "message": "Phiếu kiểm định đã bị khóa bất biến",
                        "type": "inspection_record_locked",
                    }
                ],
            )

        if (
            record.overall_grade == OverallGrade.REJECTED.value
            or device.status == DeviceStatus.RETURNED_TO_SELLER.value
        ):
            current_status = device.status
            session.rollback()
            raise ConflictError(
                f"Thiết bị '{device.receipt_code}' đã bị loại ở Cổng 1 hoặc hoàn trả người bán "
                f"({current_status}), không thể ghi nhận quyết định Cổng 2 (BR-02, TR-04)",
                errors=[
                    {
                        "field": "status",
                        "message": (
                            f"Thiết bị đang ở trạng thái '{current_status}' hoặc hạng REJECTED"
                        ),
                        "type": "device_rejected_or_returned",
                    }
                ],
            )

        if device.status != DeviceStatus.INSPECTING.value:
            current_status = device.status
            session.rollback()
            raise ConflictError(
                f"Không thể cập nhật quyết định người bán khi thiết bị đang ở trạng thái "
                f"'{current_status}' (yêu cầu INSPECTING)",
                errors=[
                    {
                        "field": "status",
                        "message": (
                            f"Chuyển trạng thái Cổng 2 từ '{current_status}' vi phạm vòng đời BR-02"
                        ),
                        "type": "invalid_device_status_for_seller_decision",
                    }
                ],
            )

        if record.seller_agreed is not None:
            session.rollback()
            raise ConflictError(
                "Quyết định người bán ở Cổng 2 cho phiếu kiểm định này đã được ghi nhận trước đó",
                errors=[
                    {
                        "field": "seller_agreed",
                        "message": "Không thể ghi đè quyết định Cổng 2 đã xác nhận",
                        "type": "seller_decision_already_recorded",
                    }
                ],
            )

        latest_record = InspectionRepository.get_latest_record_by_device_id(
            session,
            device.device_id,
        )
        if latest_record is None or latest_record.record_id != record.record_id:
            session.rollback()
            raise ConflictError(
                "Chỉ được ghi nhận quyết định Cổng 2 trên phiếu kiểm định mới nhất của thiết bị",
                errors=[
                    {
                        "field": "record_id",
                        "message": "Phiếu kiểm định không phải bản mới nhất",
                        "type": "stale_inspection_record",
                    }
                ],
            )

        fail_replace_count = InspectionRepository.count_fail_replace_details(session, record_id)
        requires_refurbish = fail_replace_count > 0
        previous_status = DeviceStatus(device.status)
        new_status = (
            DeviceStatus.WAITING_APPROVAL
            if payload.seller_agreed
            else DeviceStatus.RETURNED_TO_SELLER
        )

        record.seller_agreed = payload.seller_agreed
        device.status = new_status.value

        audit_payload: dict[str, object] = {
            "device_id": device.device_id,
            "receipt_code": device.receipt_code,
            "previous_status": previous_status.value,
            "new_status": new_status.value,
            "seller_agreed": payload.seller_agreed,
            "overall_score": record.overall_score,
            "overall_grade": record.overall_grade,
            "suggested_price": (
                str(record.suggested_price) if record.suggested_price is not None else None
            ),
            "requires_refurbish": requires_refurbish,
            "note": payload.note,
        }
        if not payload.seller_agreed:
            audit_payload["notify_roles"] = ["SALESPERSON", "ADMIN"]

        audit_log = AuditLog(
            log_id=generate_uuid_str(),
            actor_id=actor.user_id,
            action="SELLER_DECISION",
            entity_name="inspection_records",
            entity_id=record.record_id,
            payload_json=audit_payload,
        )
        InspectionRepository.add_audit_log(session, audit_log)
        session.commit()
        session.refresh(audit_log)

        if not payload.seller_agreed:
            next_hint = (
                "Người bán từ chối giá đề xuất; thiết bị đã chuyển sang hoàn trả người bán"
            )
        elif requires_refurbish:
            next_hint = (
                "Người bán đồng ý giá; thiết bị chuyển chờ Quản trị viên duyệt xuất kho (Cổng 3)"
            )
        else:
            next_hint = (
                "Người bán đồng ý và không cần thay linh kiện; chờ Quản trị viên khóa phiếu"
            )

        return SellerDecisionPayload(
            record_id=record.record_id,
            device_id=device.device_id,
            receipt_code=device.receipt_code,
            imei_1=device.imei_1,
            previous_device_status=previous_status,
            device_status=new_status,
            overall_score=record.overall_score,
            overall_grade=OverallGrade(record.overall_grade),
            total_replacement_cost=record.total_replacement_cost,
            suggested_price=record.suggested_price,
            seller_agreed=payload.seller_agreed,
            requires_refurbish=requires_refurbish,
            decided_by=actor.user_id,
            decided_by_name=actor.full_name,
            decided_at=audit_log.created_at,
            next_step_hint=next_hint,
        )

    @staticmethod
    def _validate_gate3_record_and_device(
        session: Session,
        *,
        record_id: str,
    ) -> tuple[InspectionRecord, Device]:
        """Khóa record + device bằng FOR UPDATE và kiểm tra điều kiện tiên quyết Cổng 3."""
        record = InspectionRepository.get_record_for_update(session, record_id)
        if record is None:
            session.rollback()
            raise NotFoundError(
                f"Không tìm thấy phiếu kiểm định '{record_id}'",
                errors=[
                    {
                        "field": "record_id",
                        "message": "Phiếu kiểm định không tồn tại",
                        "type": "inspection_record_not_found",
                    }
                ],
            )

        device = DeviceRepository.get_device_for_update(session, record.device_id)
        assert device is not None

        if record.is_locked:
            session.rollback()
            raise ConflictError(
                "Phiếu kiểm định đã được khóa bất biến (BR-04), không thể duyệt xuất kho Cổng 3",
                errors=[
                    {
                        "field": "is_locked",
                        "message": "Phiếu kiểm định đã bị khóa bất biến",
                        "type": "inspection_record_locked",
                    }
                ],
            )

        if (
            record.overall_grade == OverallGrade.REJECTED.value
            or device.status == DeviceStatus.RETURNED_TO_SELLER.value
        ):
            current_status = device.status
            session.rollback()
            raise ConflictError(
                f"Thiết bị '{device.receipt_code}' đã bị loại hoặc hoàn trả người bán "
                f"({current_status}), không thể duyệt xuất kho linh kiện (BR-02, TR-04)",
                errors=[
                    {
                        "field": "status",
                        "message": (
                            f"Thiết bị đang ở trạng thái '{current_status}' "
                            "hoặc hạng REJECTED"
                        ),
                        "type": "device_rejected_or_returned",
                    }
                ],
            )

        if device.status != DeviceStatus.WAITING_APPROVAL.value:
            current_status = device.status
            session.rollback()
            raise ConflictError(
                f"Không thể duyệt xuất kho khi thiết bị đang ở trạng thái "
                f"'{current_status}' (yêu cầu WAITING_APPROVAL)",
                errors=[
                    {
                        "field": "status",
                        "message": (
                            f"Chuyển trạng thái Cổng 3 từ '{current_status}' vi phạm vòng đời BR-02"
                        ),
                        "type": "invalid_device_status_for_approve_parts",
                    }
                ],
            )

        if record.seller_agreed is not True:
            session.rollback()
            raise ConflictError(
                "Người bán chưa xác nhận đồng ý giá thu mua ở Cổng 2",
                errors=[
                    {
                        "field": "seller_agreed",
                        "message": (
                            "Chỉ được xuất kho sau khi người bán đồng ý giá "
                            "(seller_agreed=true)"
                        ),
                        "type": "seller_decision_required",
                    }
                ],
            )

        latest_record = InspectionRepository.get_latest_record_by_device_id(
            session,
            device.device_id,
        )
        if latest_record is None or latest_record.record_id != record.record_id:
            session.rollback()
            raise ConflictError(
                "Chỉ được duyệt xuất kho trên phiếu kiểm định mới nhất của thiết bị",
                errors=[
                    {
                        "field": "record_id",
                        "message": "Phiếu kiểm định không phải bản mới nhất",
                        "type": "stale_inspection_record",
                    }
                ],
            )

        if InspectionRepository.count_replacements_by_record_id(session, record_id) > 0:
            session.rollback()
            raise ConflictError(
                "Phiếu kiểm định này đã được duyệt xuất kho linh kiện trước đó",
                errors=[
                    {
                        "field": "record_id",
                        "message": "Không thể duyệt xuất kho trùng lặp cho cùng một phiếu",
                        "type": "parts_already_approved",
                    }
                ],
            )

        return record, device

    @staticmethod
    def _resolve_gate3_issue_plan(
        session: Session,
        *,
        details: list[InspectionDetail],
        overrides: list[ApprovePartItemOverride] | None,
    ) -> list[tuple[InspectionDetail, str, int, str | None]]:
        """Kết hợp suggested_part_id với điều chỉnh của Admin cho toàn bộ mục FAIL_REPLACE."""
        all_details_by_criteria = {det.criteria_id: det for det in details}
        fail_replace_details = [
            det
            for det in details
            if det.result_status == InspectionResultStatus.FAIL_REPLACE.value
        ]
        if not fail_replace_details:
            session.rollback()
            raise ConflictError(
                "Phiếu kiểm định không có hạng mục FAIL_REPLACE cần thay thế; "
                "Quản trị viên có thể chuyển thẳng sang bước khóa phiếu",
                errors=[
                    {
                        "field": "details",
                        "message": "Thiết bị không phát sinh linh kiện cần xuất kho (BR-02)",
                        "type": "no_parts_required_for_refurbish",
                    }
                ],
            )

        override_map: dict[str, ApprovePartItemOverride] = {}
        for item in overrides or []:
            if item.criteria_id in override_map:
                session.rollback()
                raise BadRequestError(
                    f"Tiêu chí '{item.criteria_id}' bị khai báo trùng lặp trong danh sách xuất kho",
                    errors=[
                        {
                            "field": "items",
                            "message": f"Trùng lặp criteria_id '{item.criteria_id}'",
                            "type": "duplicate_criteria_id",
                        }
                    ],
                )
            detail = all_details_by_criteria.get(item.criteria_id)
            if detail is None:
                session.rollback()
                raise BadRequestError(
                    f"Tiêu chí '{item.criteria_id}' không tồn tại trong phiếu kiểm định",
                    errors=[
                        {
                            "field": "items",
                            "message": f"Không tìm thấy '{item.criteria_id}' trong phiếu",
                            "type": "unknown_criteria_id_in_record",
                        }
                    ],
                )
            if detail.result_status != InspectionResultStatus.FAIL_REPLACE.value:
                session.rollback()
                raise BadRequestError(
                    f"Hạng mục '{item.criteria_id}' có trạng thái '{detail.result_status}', "
                    "chỉ được duyệt xuất linh kiện cho hạng mục FAIL_REPLACE",
                    errors=[
                        {
                            "field": "items",
                            "message": (
                                f"Hạng mục '{item.criteria_id}' không phải loại FAIL_REPLACE"
                            ),
                            "type": "criteria_not_fail_replace",
                        }
                    ],
                )
            override_map[item.criteria_id] = item

        plan: list[tuple[InspectionDetail, str, int, str | None]] = []
        missing_suggestions: list[str] = []
        for detail in fail_replace_details:
            original_part_id = detail.suggested_part_id
            override = override_map.get(detail.criteria_id)
            target_part_id = override.part_id if override is not None else original_part_id
            target_qty = override.quantity if override is not None else 1
            if target_part_id is None:
                missing_suggestions.append(detail.criteria_id)
                continue
            plan.append((detail, target_part_id, target_qty, original_part_id))

        if missing_suggestions:
            session.rollback()
            raise BadRequestError(
                f"Hạng mục FAIL_REPLACE ({', '.join(missing_suggestions)}) chưa gắn "
                "linh kiện đề xuất; vui lòng chỉ định part_id để xuất kho",
                errors=[
                    {
                        "field": "suggested_part_id",
                        "message": (
                            f"Thiếu linh kiện xuất kho cho: {', '.join(missing_suggestions)}"
                        ),
                        "type": "missing_part_id_for_fail_replace",
                    }
                ],
            )

        return plan

    @classmethod
    def approve_parts(
        cls,
        session: Session,
        *,
        record_id: str,
        payload: ApprovePartsRequest,
        actor: User,
    ) -> ApprovePartsPayload:
        """Cổng 3: trừ kho (SELECT FOR UPDATE), ghi replacement_history -> REFURBISHING."""
        record, device = cls._validate_gate3_record_and_device(session, record_id=record_id)
        details = InspectionRepository.list_details_by_record_id(session, record_id)
        issue_plan = cls._resolve_gate3_issue_plan(
            session,
            details=details,
            overrides=payload.items,
        )

        # Tổng hợp nhu cầu theo part_id trước khi khóa hàng theo thứ tự tăng dần để tránh deadlock
        required_qty_by_part: dict[str, int] = {}
        for _, part_id, quantity, _ in issue_plan:
            required_qty_by_part[part_id] = required_qty_by_part.get(part_id, 0) + quantity

        part_ids = list(required_qty_by_part.keys())
        locked_parts = InspectionRepository.lock_spare_parts_for_update(session, part_ids)
        missing_part_ids = [pid for pid in sorted(part_ids) if pid not in locked_parts]
        if missing_part_ids:
            session.rollback()
            raise NotFoundError(
                f"Không tìm thấy linh kiện '{missing_part_ids[0]}' trong kho để xuất",
                errors=[
                    {
                        "field": "part_id",
                        "message": f"Linh kiện không tồn tại: {', '.join(missing_part_ids)}",
                        "type": "spare_part_not_found",
                    }
                ],
            )

        # Kiểm tra toàn bộ tồn kho khả dụng (bao gồm trường hợp 2 mục dùng chung 1 mã linh kiện)
        shortage_labels: list[str] = []
        shortage_errors: list[dict[str, object]] = []
        for pid in sorted(required_qty_by_part.keys()):
            part = locked_parts[pid]
            needed_qty = required_qty_by_part[pid]
            if part.stock_quantity < needed_qty:
                shortage_labels.append(
                    f"{part.part_name} [{part.part_code}] "
                    f"(tồn {part.stock_quantity}, cần {needed_qty})"
                )
                shortage_errors.append(
                    {
                        "field": "stock_quantity",
                        "message": (
                            f"Linh kiện trong kho không đủ cho {part.part_code}: "
                            f"tồn {part.stock_quantity}, yêu cầu {needed_qty}"
                        ),
                        "type": "insufficient_part_stock",
                        "part_id": part.part_id,
                        "part_code": part.part_code,
                        "available_stock": part.stock_quantity,
                        "requested_quantity": needed_qty,
                    }
                )

        if shortage_errors:
            session.rollback()
            raise ConflictError(
                f"Linh kiện trong kho không đủ: {'; '.join(shortage_labels)}",
                errors=shortage_errors,
            )

        previous_status = DeviceStatus(device.status)
        replacement_rows: list[ReplacementHistory] = []
        item_metadata: list[tuple[InspectionDetail, SparePart, int, bool, str | None]] = []

        for detail, target_part_id, qty, original_part_id in issue_plan:
            part = locked_parts[target_part_id]
            part.stock_quantity = part.stock_quantity - qty
            part.updated_at = func.current_timestamp()

            is_overridden = target_part_id != original_part_id
            if is_overridden:
                detail.suggested_part_id = target_part_id

            rep_row = ReplacementHistory(
                replacement_id=generate_uuid_str(),
                device_id=device.device_id,
                record_id=record.record_id,
                part_id=part.part_id,
                criteria_id=detail.criteria_id,
                quantity=qty,
                unit_cost_snapshot=part.unit_price,
                approved_by=actor.user_id,
                replaced_by=None,
            )
            replacement_rows.append(rep_row)
            item_metadata.append((detail, part, qty, is_overridden, original_part_id))

        record.approved_by = actor.user_id
        device.status = DeviceStatus.REFURBISHING.value

        approved_total_cost = sum(
            (rep.unit_cost_snapshot * rep.quantity for rep in replacement_rows),
            Decimal("0.00"),
        ).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        total_units_issued = sum(rep.quantity for rep in replacement_rows)

        audit_log = AuditLog(
            log_id=generate_uuid_str(),
            actor_id=actor.user_id,
            action="APPROVE_PARTS",
            entity_name="inspection_records",
            entity_id=record.record_id,
            payload_json={
                "device_id": device.device_id,
                "receipt_code": device.receipt_code,
                "previous_status": previous_status.value,
                "new_status": DeviceStatus.REFURBISHING.value,
                "total_items_issued": len(replacement_rows),
                "total_units_issued": total_units_issued,
                "approved_total_cost": str(approved_total_cost),
                "note": payload.note,
                "items": [
                    {
                        "criteria_id": det.criteria_id,
                        "part_id": part.part_id,
                        "part_code": part.part_code,
                        "quantity": qty,
                        "unit_cost_snapshot": str(part.unit_price),
                        "remaining_stock": part.stock_quantity,
                        "is_overridden": is_overridden,
                        "original_suggested_part_id": orig_pid,
                    }
                    for det, part, qty, is_overridden, orig_pid in item_metadata
                ],
            },
        )

        try:
            with session.begin_nested():
                InspectionRepository.add_replacements(session, replacement_rows)
                InspectionRepository.add_audit_log(session, audit_log)
                session.flush()
        except IntegrityError as exc:
            constraint_name = cls._extract_pg_constraint_name(exc).lower()
            combined = f"{constraint_name} {str(exc.orig or exc).lower()}"
            session.rollback()
            if "ck_spare_parts_stock_quantity" in combined:
                raise ConflictError(
                    "Linh kiện trong kho không đủ để thực hiện giao dịch xuất kho (BR-05)",
                    errors=[
                        {
                            "field": "stock_quantity",
                            "message": "Tồn kho linh kiện không thể nhỏ hơn 0",
                            "type": "insufficient_part_stock",
                        }
                    ],
                ) from exc
            raise

        session.commit()
        session.refresh(audit_log)
        for rep in replacement_rows:
            session.refresh(rep)

        response_items: list[ApprovedReplacementItemPayload] = []
        for rep, (det, part, qty, is_overridden, orig_pid) in zip(
            replacement_rows,
            item_metadata,
            strict=True,
        ):
            line_total = (rep.unit_cost_snapshot * qty).quantize(
                Decimal("0.01"), rounding=ROUND_HALF_UP
            )
            response_items.append(
                ApprovedReplacementItemPayload(
                    replacement_id=rep.replacement_id,
                    criteria_id=det.criteria_id,
                    part_id=part.part_id,
                    part_code=part.part_code,
                    part_name=part.part_name,
                    category=part.category,
                    quantity=qty,
                    unit_cost_snapshot=rep.unit_cost_snapshot,
                    line_total_cost=line_total,
                    remaining_stock=part.stock_quantity,
                    min_stock_threshold=part.min_stock_threshold,
                    is_low_stock=part.stock_quantity <= part.min_stock_threshold,
                    is_out_of_stock=part.stock_quantity == 0,
                    is_overridden=is_overridden,
                    original_suggested_part_id=orig_pid,
                    approved_by=actor.user_id,
                    approved_by_name=actor.full_name,
                    replaced_by=rep.replaced_by,
                    replaced_at=rep.replaced_at,
                )
            )

        return ApprovePartsPayload(
            record_id=record.record_id,
            device_id=device.device_id,
            receipt_code=device.receipt_code,
            imei_1=device.imei_1,
            previous_device_status=previous_status,
            device_status=DeviceStatus.REFURBISHING,
            approved_by=actor.user_id,
            approved_by_name=actor.full_name,
            approved_at=audit_log.created_at,
            total_items_issued=len(response_items),
            total_units_issued=total_units_issued,
            approved_total_cost=approved_total_cost,
            items=response_items,
            next_step_hint=(
                "Đã xuất kho linh kiện nguyên tử; thiết bị chuyển sang đang tân trang "
                "chờ Kỹ thuật viên xác nhận hoàn tất thay thế"
            ),
        )

    @staticmethod
    def ensure_refurbish_ready_for_lock(
        session: Session,
        *,
        record: InspectionRecord,
        device: Device,
        replacements: Sequence[ReplacementHistory] | None = None,
    ) -> None:
        """Kiểm tra điều kiện TR-05 trước khi Admin khóa phiếu từ trạng thái REFURBISHING."""
        if device.status != DeviceStatus.REFURBISHING.value:
            return

        resolved_replacements = (
            list(replacements)
            if replacements is not None
            else InspectionRepository.list_replacements_by_record_id(session, record.record_id)
        )
        if not resolved_replacements:
            raise ConflictError(
                "Thiết bị đang ở trạng thái REFURBISHING nhưng chưa có bản ghi xuất kho linh kiện",
                errors=[
                    {
                        "field": "replacement_history",
                        "message": "Chưa có dữ liệu xuất kho linh kiện hợp lệ cho phiếu kiểm định",
                        "type": "missing_replacements_for_refurbish",
                    }
                ],
            )

        pending_items = [rep for rep in resolved_replacements if rep.replaced_by is None]
        if pending_items:
            pending_labels = sorted({rep.criteria_id or rep.part_id for rep in pending_items})
            raise ConflictError(
                "Yêu cầu kỹ thuật viên xác nhận hoàn tất thay linh kiện trước khi khóa phiếu "
                f"(còn {len(pending_items)} linh kiện chưa xác nhận: {', '.join(pending_labels)})",
                errors=[
                    {
                        "field": "replaced_by",
                        "message": (
                            "Còn bản ghi replacement_history có replaced_by = NULL "
                            "(chưa gọi POST /complete-refurbish theo TR-05)"
                        ),
                        "type": "refurbish_not_completed",
                        "pending_replacement_ids": [rep.replacement_id for rep in pending_items],
                    }
                ],
            )

    @staticmethod
    def _validate_complete_refurbish_record_and_device(
        session: Session,
        *,
        record_id: str,
    ) -> tuple[InspectionRecord, Device]:
        """Khóa record + device bằng FOR UPDATE và kiểm tra điều kiện tiên quyết TR-05."""
        record = InspectionRepository.get_record_for_update(session, record_id)
        if record is None:
            session.rollback()
            raise NotFoundError(
                f"Không tìm thấy phiếu kiểm định '{record_id}'",
                errors=[
                    {
                        "field": "record_id",
                        "message": "Phiếu kiểm định không tồn tại",
                        "type": "inspection_record_not_found",
                    }
                ],
            )

        device = DeviceRepository.get_device_for_update(session, record.device_id)
        assert device is not None

        if record.is_locked:
            session.rollback()
            raise ConflictError(
                "Phiếu kiểm định đã được khóa bất biến (BR-04), "
                "không thể xác nhận hoàn tất thay linh kiện",
                errors=[
                    {
                        "field": "is_locked",
                        "message": "Phiếu kiểm định đã bị khóa bất biến",
                        "type": "inspection_record_locked",
                    }
                ],
            )

        if (
            record.overall_grade == OverallGrade.REJECTED.value
            or device.status == DeviceStatus.RETURNED_TO_SELLER.value
        ):
            current_status = device.status
            session.rollback()
            raise ConflictError(
                f"Thiết bị '{device.receipt_code}' đã bị loại hoặc hoàn trả người bán "
                f"({current_status}), không thể xác nhận hoàn tất thay linh kiện (BR-02, TR-04)",
                errors=[
                    {
                        "field": "status",
                        "message": (
                            f"Thiết bị đang ở trạng thái '{current_status}' hoặc hạng REJECTED"
                        ),
                        "type": "device_rejected_or_returned",
                    }
                ],
            )

        if device.status != DeviceStatus.REFURBISHING.value:
            current_status = device.status
            session.rollback()
            raise ConflictError(
                f"Không thể xác nhận hoàn tất thay linh kiện khi thiết bị đang ở trạng thái "
                f"'{current_status}' (yêu cầu REFURBISHING)",
                errors=[
                    {
                        "field": "status",
                        "message": (
                            f"Thao tác complete-refurbish từ trạng thái '{current_status}' "
                            "vi phạm vòng đời BR-02/TR-05"
                        ),
                        "type": "invalid_device_status_for_complete_refurbish",
                    }
                ],
            )

        if record.seller_agreed is not True:
            session.rollback()
            raise ConflictError(
                "Người bán chưa xác nhận đồng ý giá thu mua ở Cổng 2",
                errors=[
                    {
                        "field": "seller_agreed",
                        "message": "Chỉ được xác nhận thay thế khi người bán đã đồng ý giá",
                        "type": "seller_decision_required",
                    }
                ],
            )

        latest_record = InspectionRepository.get_latest_record_by_device_id(
            session,
            device.device_id,
        )
        if latest_record is None or latest_record.record_id != record.record_id:
            session.rollback()
            raise ConflictError(
                "Chỉ được xác nhận hoàn tất thay linh kiện trên phiếu kiểm định mới nhất",
                errors=[
                    {
                        "field": "record_id",
                        "message": "Phiếu kiểm định không phải bản mới nhất",
                        "type": "stale_inspection_record",
                    }
                ],
            )

        return record, device

    @staticmethod
    def _select_target_replacements(
        session: Session,
        *,
        replacements: list[ReplacementHistory],
        requested_ids: list[str] | None,
    ) -> list[ReplacementHistory]:
        """Xác định các bản ghi replacement_history cần đánh dấu replaced_by trong request."""
        if not replacements:
            session.rollback()
            raise ConflictError(
                "Phiếu kiểm định chưa có linh kiện nào được duyệt xuất kho ở Cổng 3",
                errors=[
                    {
                        "field": "replacement_history",
                        "message": "Không tìm thấy bản ghi xuất kho linh kiện cho phiếu này",
                        "type": "no_approved_replacements_found",
                    }
                ],
            )

        if requested_ids is None:
            pending = [rep for rep in replacements if rep.replaced_by is None]
            if not pending:
                session.rollback()
                raise ConflictError(
                    "Toàn bộ linh kiện thay thế của phiếu kiểm định này đã được xác nhận "
                    "hoàn tất trước đó",
                    errors=[
                        {
                            "field": "replacement_history",
                            "message": "Không còn linh kiện đang chờ xác nhận hoàn tất (TR-05)",
                            "type": "refurbish_already_completed",
                        }
                    ],
                )
            return pending

        seen: set[str] = set()
        for rep_id in requested_ids:
            if rep_id in seen:
                session.rollback()
                raise BadRequestError(
                    f"Mã bản ghi thay thế '{rep_id}' bị khai báo trùng lặp trong danh sách",
                    errors=[
                        {
                            "field": "replacement_ids",
                            "message": f"Trùng lặp replacement_id '{rep_id}'",
                            "type": "duplicate_replacement_id",
                        }
                    ],
                )
            seen.add(rep_id)

        by_id = {rep.replacement_id: rep for rep in replacements}
        missing_ids = [rep_id for rep_id in requested_ids if rep_id not in by_id]
        if missing_ids:
            session.rollback()
            raise NotFoundError(
                f"Không tìm thấy bản ghi xuất kho linh kiện '{missing_ids[0]}' "
                "thuộc phiếu kiểm định này",
                errors=[
                    {
                        "field": "replacement_ids",
                        "message": f"replacement_id không hợp lệ: {', '.join(missing_ids)}",
                        "type": "replacement_not_found",
                    }
                ],
            )

        already_done = [by_id[rep_id] for rep_id in requested_ids if by_id[rep_id].replaced_by]
        if already_done:
            done_ids = [rep.replacement_id for rep in already_done]
            session.rollback()
            raise ConflictError(
                f"Bản ghi thay thế '{done_ids[0]}' đã được xác nhận hoàn tất trước đó",
                errors=[
                    {
                        "field": "replacement_ids",
                        "message": f"Linh kiện đã hoàn tất trước đó: {', '.join(done_ids)}",
                        "type": "replacement_already_completed",
                    }
                ],
            )

        return [by_id[rep_id] for rep_id in requested_ids]

    @classmethod
    def complete_refurbish(
        cls,
        session: Session,
        *,
        record_id: str,
        payload: CompleteRefurbishRequest,
        actor: User,
    ) -> CompleteRefurbishPayload:
        """TR-05: Technician xác nhận thay xong, ghi replaced_by & tính lại OverallScore/Grade."""
        record, device = cls._validate_complete_refurbish_record_and_device(
            session,
            record_id=record_id,
        )
        replacements = InspectionRepository.lock_replacements_for_update(session, record_id)
        target_replacements = cls._select_target_replacements(
            session,
            replacements=replacements,
            requested_ids=payload.replacement_ids,
        )

        previous_overall_score = record.overall_score
        previous_overall_grade = OverallGrade(record.overall_grade)

        completed_now_ids = {rep.replacement_id for rep in target_replacements}
        for rep in target_replacements:
            rep.replaced_by = actor.user_id
            rep.replaced_at = func.current_timestamp()

        replacements_by_criteria: dict[str, list[ReplacementHistory]] = {}
        for rep in replacements:
            if rep.criteria_id is not None:
                replacements_by_criteria.setdefault(rep.criteria_id, []).append(rep)
        completed_criteria_ids = {
            cid
            for cid, rows in replacements_by_criteria.items()
            if rows and all(row.replaced_by is not None for row in rows)
        }

        actual_replacement_cost = sum(
            (rep.unit_cost_snapshot * rep.quantity for rep in replacements),
            Decimal("0.00"),
        ).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

        details = InspectionRepository.list_details_by_record_id(session, record_id)
        criteria_rows = InspectionRepository.list_all_criteria(session)
        criteria_rules = {
            row.criteria_id: CriterionRuleBound(
                criteria_id=row.criteria_id,
                min_deduction=row.min_deduction,
                max_deduction=row.max_deduction,
                is_critical=row.is_critical,
            )
            for row in criteria_rows
        }
        criteria_order = {row.criteria_id: row.display_order for row in criteria_rows}

        scoring_inputs = [
            ScoringItemInput(
                criteria_id=det.criteria_id,
                result_status=InspectionResultStatus(det.result_status),
                deducted_points=det.deducted_points,
                is_critical=(
                    criteria_rules[det.criteria_id].is_critical
                    if det.criteria_id in criteria_rules
                    else False
                ),
            )
            for det in details
        ]
        device_model = DeviceRepository.get_model_by_id(session, device.model_id)
        assert device_model is not None

        pricing = InspectionPricingService.evaluate(
            scoring_inputs,
            base_market_price=device_model.base_market_price,
            total_replacement_cost=actual_replacement_cost,
            replaced_criteria_ids=completed_criteria_ids,
            criteria_rules=None,
            require_all_criteria=False,
        )

        # Cập nhật OverallScore/Grade & chi phí linh kiện thực tế; giữ nguyên suggested_price Cổng 2
        record.overall_score = pricing.overall_score
        record.overall_grade = pricing.overall_grade.value
        record.total_replacement_cost = actual_replacement_cost
        device.updated_at = func.current_timestamp()

        total_replacements = len(replacements)
        completed_count = sum(1 for rep in replacements if rep.replaced_by is not None)
        pending_count = total_replacements - completed_count
        is_refurbish_completed = total_replacements > 0 and pending_count == 0
        restored_criteria_sorted = sorted(
            completed_criteria_ids,
            key=lambda cid: (criteria_order.get(cid, 999), cid),
        )

        audit_log = AuditLog(
            log_id=generate_uuid_str(),
            actor_id=actor.user_id,
            action="COMPLETE_REFURBISH",
            entity_name="inspection_records",
            entity_id=record.record_id,
            payload_json={
                "device_id": device.device_id,
                "receipt_code": device.receipt_code,
                "device_status": device.status,
                "previous_overall_score": previous_overall_score,
                "overall_score": pricing.overall_score,
                "previous_overall_grade": previous_overall_grade.value,
                "overall_grade": pricing.overall_grade.value,
                "restored_points": pricing.restored_points,
                "restored_criteria_ids": restored_criteria_sorted,
                "total_replacement_cost": str(actual_replacement_cost),
                "completed_now_count": len(target_replacements),
                "completed_replacements": completed_count,
                "pending_replacements": pending_count,
                "is_refurbish_completed": is_refurbish_completed,
                "ready_for_lock": is_refurbish_completed,
                "note": payload.note,
                "items": [
                    {
                        "replacement_id": rep.replacement_id,
                        "criteria_id": rep.criteria_id,
                        "part_id": rep.part_id,
                        "quantity": rep.quantity,
                        "replaced_by": actor.user_id,
                    }
                    for rep in target_replacements
                ],
            },
        )
        InspectionRepository.add_audit_log(session, audit_log)
        session.commit()

        session.refresh(audit_log)
        for rep in replacements:
            session.refresh(rep)

        parts_map = InspectionRepository.get_spare_parts_by_ids(
            session,
            [rep.part_id for rep in replacements],
        )
        user_ids = [
            uid
            for rep in replacements
            for uid in (rep.approved_by, rep.replaced_by)
            if uid is not None
        ]
        users_map = InspectionRepository.get_users_by_ids(session, user_ids)

        ordered_replacements = sorted(
            replacements,
            key=lambda rep: (
                criteria_order.get(rep.criteria_id or "", 999),
                rep.criteria_id or "",
                rep.replacement_id,
            ),
        )
        hide_unit_cost = actor.role == UserRole.TECHNICIAN.value
        response_items: list[RefurbishedReplacementItemPayload] = []
        for rep in ordered_replacements:
            part = parts_map.get(rep.part_id)
            approver = users_map.get(rep.approved_by)
            replacer = users_map.get(rep.replaced_by) if rep.replaced_by else None
            response_items.append(
                RefurbishedReplacementItemPayload(
                    replacement_id=rep.replacement_id,
                    criteria_id=rep.criteria_id,
                    part_id=rep.part_id,
                    part_code=part.part_code if part else rep.part_id,
                    part_name=part.part_name if part else rep.part_id,
                    category=part.category if part else "",
                    quantity=rep.quantity,
                    unit_cost_snapshot=None if hide_unit_cost else rep.unit_cost_snapshot,
                    approved_by=rep.approved_by,
                    approved_by_name=approver.full_name if approver else None,
                    replaced_by=rep.replaced_by,
                    replaced_by_name=replacer.full_name if replacer else None,
                    replaced_at=rep.replaced_at,
                    is_completed=rep.replaced_by is not None,
                    completed_in_this_request=rep.replacement_id in completed_now_ids,
                )
            )

        if is_refurbish_completed:
            next_hint = (
                "Đã hoàn tất thay thế toàn bộ linh kiện và tính lại điểm/hạng; "
                "thiết bị sẵn sàng để Quản trị viên chốt giá bán lẻ và khóa phiếu bất biến"
            )
        else:
            next_hint = (
                f"Đã xác nhận {completed_count}/{total_replacements} linh kiện thay thế; "
                f"còn {pending_count} linh kiện cần hoàn tất trước khi Quản trị viên khóa phiếu"
            )

        return CompleteRefurbishPayload(
            record_id=record.record_id,
            device_id=device.device_id,
            receipt_code=device.receipt_code,
            imei_1=device.imei_1,
            device_status=DeviceStatus(device.status),
            previous_overall_score=previous_overall_score,
            overall_score=pricing.overall_score,
            restored_points=pricing.restored_points,
            previous_overall_grade=previous_overall_grade,
            overall_grade=pricing.overall_grade,
            has_major_module_replacement=pricing.has_major_module_replacement,
            recommended_warranty_months=pricing.recommended_warranty_months,
            total_replacement_cost=actual_replacement_cost,
            suggested_price=record.suggested_price,
            completed_by=actor.user_id,
            completed_by_name=actor.full_name,
            completed_at=audit_log.created_at,
            total_replacements=total_replacements,
            completed_replacements=completed_count,
            pending_replacements=pending_count,
            is_refurbish_completed=is_refurbish_completed,
            ready_for_lock=is_refurbish_completed,
            restored_criteria_ids=restored_criteria_sorted,
            items=response_items,
            next_step_hint=next_hint,
        )

    @classmethod
    def _validate_lock_record_and_device(
        cls,
        session: Session,
        *,
        record_id: str,
    ) -> tuple[
        InspectionRecord,
        Device,
        Literal["DIRECT_WITHOUT_REPLACEMENT", "AFTER_REFURBISH"],
    ]:
        """Khóa record + device bằng FOR UPDATE và kiểm tra 2 nhánh khóa hợp lệ BR-02/TR-05."""
        record = InspectionRepository.get_record_for_update(session, record_id)
        if record is None:
            session.rollback()
            raise NotFoundError(
                f"Không tìm thấy phiếu kiểm định '{record_id}'",
                errors=[
                    {
                        "field": "record_id",
                        "message": "Phiếu kiểm định không tồn tại",
                        "type": "inspection_record_not_found",
                    }
                ],
            )

        device = DeviceRepository.get_device_for_update(session, record.device_id)
        assert device is not None

        if record.is_locked:
            session.rollback()
            raise ConflictError(
                "Phiếu kiểm định đã được khóa bất biến (BR-04), không thể khóa lại",
                errors=[
                    {
                        "field": "is_locked",
                        "message": "Phiếu kiểm định đã bị khóa bất biến",
                        "type": "inspection_record_locked",
                    }
                ],
            )

        if (
            record.overall_grade == OverallGrade.REJECTED.value
            or device.status == DeviceStatus.RETURNED_TO_SELLER.value
        ):
            current_status = device.status
            session.rollback()
            raise ConflictError(
                f"Thiết bị '{device.receipt_code}' đã bị loại hoặc hoàn trả người bán "
                f"({current_status}), không thể khóa phiếu kiểm định (BR-02, TR-04)",
                errors=[
                    {
                        "field": "status",
                        "message": (
                            f"Thiết bị đang ở trạng thái '{current_status}' hoặc hạng REJECTED"
                        ),
                        "type": "device_rejected_or_returned",
                    }
                ],
            )

        if record.seller_agreed is not True:
            session.rollback()
            raise ConflictError(
                "Người bán chưa xác nhận đồng ý giá thu mua ở Cổng 2",
                errors=[
                    {
                        "field": "seller_agreed",
                        "message": "Chỉ được khóa phiếu sau khi người bán đồng ý giá thu mua",
                        "type": "seller_decision_required",
                    }
                ],
            )

        latest_record = InspectionRepository.get_latest_record_by_device_id(
            session,
            device.device_id,
        )
        if latest_record is None or latest_record.record_id != record.record_id:
            session.rollback()
            raise ConflictError(
                "Chỉ được khóa bất biến trên phiếu kiểm định mới nhất của thiết bị",
                errors=[
                    {
                        "field": "record_id",
                        "message": "Phiếu kiểm định không phải bản mới nhất",
                        "type": "stale_inspection_record",
                    }
                ],
            )

        if device.status == DeviceStatus.WAITING_APPROVAL.value:
            fail_replace_count = InspectionRepository.count_fail_replace_details(
                session,
                record.record_id,
            )
            replacement_count = InspectionRepository.count_replacements_by_record_id(
                session,
                record.record_id,
            )
            if fail_replace_count > 0 or replacement_count > 0:
                session.rollback()
                raise ConflictError(
                    "Phiếu kiểm định có hạng mục cần thay linh kiện; bắt buộc duyệt xuất kho "
                    "(Cổng 3) và xác nhận hoàn tất thay thế trước khi khóa phiếu",
                    errors=[
                        {
                            "field": "details",
                            "message": (
                                f"Còn {fail_replace_count} hạng mục FAIL_REPLACE chưa đi qua "
                                "Cổng 3 và complete-refurbish (BR-02, TR-05)"
                            ),
                            "type": "refurbish_required_before_lock",
                        }
                    ],
                )
            return record, device, "DIRECT_WITHOUT_REPLACEMENT"

        if device.status == DeviceStatus.REFURBISHING.value:
            locked_replacements = InspectionRepository.lock_replacements_for_update(
                session,
                record.record_id,
            )
            try:
                cls.ensure_refurbish_ready_for_lock(
                    session,
                    record=record,
                    device=device,
                    replacements=locked_replacements,
                )
            except Exception:
                session.rollback()
                raise
            return record, device, "AFTER_REFURBISH"

        current_status = device.status
        session.rollback()
        raise ConflictError(
            f"Không thể khóa phiếu kiểm định khi thiết bị đang ở trạng thái "
            f"'{current_status}' (yêu cầu WAITING_APPROVAL không thay linh kiện "
            "hoặc REFURBISHING đã hoàn tất thay thế)",
            errors=[
                {
                    "field": "status",
                    "message": (
                        f"Chuyển trạng thái khóa phiếu từ '{current_status}' vi phạm vòng đời BR-02"
                    ),
                    "type": "invalid_device_status_for_lock",
                }
            ],
        )

    @classmethod
    def lock_inspection(
        cls,
        session: Session,
        *,
        record_id: str,
        payload: LockInspectionRequest,
        actor: User,
    ) -> LockInspectionPayload:
        """Admin chốt giá bán lẻ, khóa bất biến phiếu (BR-04) và sinh token QR 64 ký tự (BR-06)."""
        record, device, lock_branch = cls._validate_lock_record_and_device(
            session,
            record_id=record_id,
        )

        previous_status = DeviceStatus(device.status)
        final_price = payload.final_retail_price.quantize(
            Decimal("0.01"),
            rounding=ROUND_HALF_UP,
        )
        grade = OverallGrade(record.overall_grade)
        warranty_months = InspectionPricingService.recommended_warranty_months(grade)

        # 1. Gán token QR 64 ký tự duy nhất & chuyển LOCKED trước khi bật is_locked=True
        #    để retry savepoint nếu hiếm gặp xung đột UNIQUE(qr_code) không chạm trigger BR-04
        had_existing_qr = QRPassportService.is_valid_token_format(device.qr_code)
        assigned_qr_code: str | None = None
        for attempt in range(MAX_QR_TOKEN_GENERATION_ATTEMPTS):
            try:
                with session.begin_nested():
                    assigned_qr_code = QRPassportService.assign_unique_token(session, device)
                    device.status = DeviceStatus.LOCKED.value
                    device.updated_at = func.current_timestamp()
                    session.flush()
                break
            except IntegrityError as exc:
                constraint_name = cls._extract_pg_constraint_name(exc).lower()
                combined = f"{constraint_name} {str(exc.orig or exc).lower()}"
                if (
                    not had_existing_qr
                    and "qr_code" in combined
                    and attempt + 1 < MAX_QR_TOKEN_GENERATION_ATTEMPTS
                ):
                    device.qr_code = None
                    continue
                session.rollback()
                raise

        if assigned_qr_code is None:
            session.rollback()
            raise ConflictError(
                "Không thể cấp mã QR Passport duy nhất cho thiết bị; vui lòng thử lại",
                errors=[
                    {
                        "field": "qr_code",
                        "message": "Xung đột cấp phát token QR 64 ký tự (BR-06)",
                        "type": "qr_token_generation_conflict",
                    }
                ],
            )

        # 2. Niêm phong bất biến phiếu kiểm định (BR-04) & ghi AuditLog trong cùng ACID TX
        record.approved_by = actor.user_id
        record.final_retail_price = final_price
        record.is_locked = True
        record.locked_at = func.current_timestamp()

        audit_log = AuditLog(
            log_id=generate_uuid_str(),
            actor_id=actor.user_id,
            action="INSPECTION_LOCK",
            entity_name="inspection_records",
            entity_id=record.record_id,
            payload_json={
                "device_id": device.device_id,
                "receipt_code": device.receipt_code,
                "previous_status": previous_status.value,
                "new_status": DeviceStatus.LOCKED.value,
                "lock_branch": lock_branch,
                "overall_score": record.overall_score,
                "overall_grade": record.overall_grade,
                "total_replacement_cost": str(record.total_replacement_cost),
                "suggested_price": (
                    str(record.suggested_price) if record.suggested_price is not None else None
                ),
                "final_retail_price": str(final_price),
                "recommended_warranty_months": warranty_months,
                "qr_code": assigned_qr_code,
                "note": payload.note,
            },
        )
        InspectionRepository.add_audit_log(session, audit_log)
        session.commit()
        session.refresh(record)

        assert record.locked_at is not None
        return LockInspectionPayload(
            record_id=record.record_id,
            device_id=device.device_id,
            receipt_code=device.receipt_code,
            imei_1=device.imei_1,
            previous_device_status=previous_status,
            device_status=DeviceStatus.LOCKED,
            lock_branch=lock_branch,
            overall_score=record.overall_score,
            overall_grade=grade,
            recommended_warranty_months=warranty_months,
            total_replacement_cost=record.total_replacement_cost,
            suggested_price=record.suggested_price,
            final_retail_price=final_price,
            is_locked=record.is_locked,
            locked_at=record.locked_at,
            approved_by=actor.user_id,
            approved_by_name=actor.full_name,
            qr_code=assigned_qr_code,
            public_trace_url=QRPassportService.build_public_trace_url(assigned_qr_code),
            next_step_hint=(
                "Đã khóa bất biến phiếu kiểm định và cấp token QR Passport 64 ký tự; "
                "Nhân viên bán hàng có thể xem/in tem QR và xác nhận dán tem để sẵn sàng bán"
            ),
        )
