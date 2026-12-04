from decimal import Decimal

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
    SparePart,
    User,
)
from app.models.common import generate_uuid_str
from app.repositories import DeviceRepository, InspectionRepository
from app.schemas.device import DeviceModelSummaryPayload
from app.schemas.inspection import (
    InspectionDetailItemPayload,
    InspectionRecordPayload,
    InspectionSubmitRequest,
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
        replaced_criteria = {
            rep.criteria_id
            for rep in record.replacement_histories
            if rep.criteria_id is not None and rep.replaced_by is not None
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
        device_model: DeviceModel = device.device_model
        return InspectionRecordPayload(
            record_id=record.record_id,
            device_id=record.device_id,
            receipt_code=device.receipt_code,
            imei_1=device.imei_1,
            device_status=DeviceStatus(device.status),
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
