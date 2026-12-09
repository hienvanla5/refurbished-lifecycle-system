from __future__ import annotations

import re
import sys
from collections.abc import Generator
from datetime import date
from decimal import Decimal
from pathlib import Path
from typing import Any
from uuid import uuid4

import pytest
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, func, select, text
from sqlalchemy.engine import make_url
from sqlalchemy.exc import DBAPIError
from sqlalchemy.orm import Session, sessionmaker

from alembic import command
from app.core.config import BACKEND_DIR, settings
from app.db.seed_inventory import REQUIRED_AI_PART_CATEGORIES
from app.db.session import get_db
from app.main import create_app
from app.models import (
    AuditLog,
    Device,
    DeviceImage,
    DeviceModel,
    DeviceStatus,
    ImageType,
    InspectionCriterion,
    InspectionDetail,
    InspectionRecord,
    InspectionResultStatus,
    OverallGrade,
    PartCompatibility,
    ReplacementHistory,
    SalesInvoice,
    SparePart,
    WarrantyTicket,
    WarrantyTicketStatus,
)
from app.repositories.part_repository import PartRepository
from app.services.inspection_pricing_service import (
    CriterionRuleBound,
    InspectionPricingService,
    ScoringItemInput,
)
from app.services.sales_service import SalesService

_SCRIPTS_DIR = BACKEND_DIR / "scripts"
if str(_SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(_SCRIPTS_DIR))

from seed_sample_data import (  # noqa: E402
    FULL_SEED_MODEL_IDS,
    seed_full_sample_data,
)

_QR_HEX_64_RE = re.compile(r"^[0-9a-f]{64}$")
_PII_FORBIDDEN_KEYS: frozenset[str] = frozenset(
    {
        "full_name",
        "phone_number",
        "cccd_number",
        "address",
        "seller_id",
        "buyer_id",
    }
)
_AUDIT_FORBIDDEN_KEYS: frozenset[str] = frozenset(
    {
        "full_name",
        "phone_number",
        "cccd_number",
        "address",
        "password",
        "password_hash",
    }
)


def _find_forbidden_keys(data: Any, forbidden: frozenset[str], path: str = "") -> list[str]:
    hits: list[str] = []
    if isinstance(data, dict):
        for key, value in data.items():
            full_key = f"{path}.{key}" if path else str(key)
            if str(key).lower() in forbidden:
                hits.append(full_key)
            hits.extend(_find_forbidden_keys(value, forbidden, full_key))
    elif isinstance(data, list):
        for idx, item in enumerate(data):
            hits.extend(_find_forbidden_keys(item, forbidden, f"{path}[{idx}]"))
    return hits


@pytest.fixture
def temp_migrated_db() -> Generator[sessionmaker[Session]]:
    """Tạo PostgreSQL DB tạm đã migrate Alembic (đủ 14 bảng, 11 indexes & 3 triggers BR-04)."""
    base_url = make_url(settings.DATABASE_URL)
    admin_url = base_url.set(database="postgres")
    temp_db_name = f"test_be033_{uuid4().hex[:12]}"
    temp_url = base_url.set(database=temp_db_name).render_as_string(hide_password=False)

    admin_engine = create_engine(admin_url, isolation_level="AUTOCOMMIT", future=True)
    with admin_engine.connect() as conn:
        conn.execute(text(f'CREATE DATABASE "{temp_db_name}"'))

    temp_engine = create_engine(temp_url, future=True)
    cfg = Config(str(BACKEND_DIR / "alembic.ini"))
    cfg.set_main_option("script_location", str(BACKEND_DIR / "alembic"))
    cfg.set_main_option("sqlalchemy.url", temp_url)
    command.upgrade(cfg, "head")

    session_factory = sessionmaker(autocommit=False, autoflush=False, bind=temp_engine)
    try:
        yield session_factory
    finally:
        temp_engine.dispose()
        with admin_engine.connect() as conn:
            conn.execute(text(f'DROP DATABASE IF EXISTS "{temp_db_name}" WITH (FORCE)'))
        admin_engine.dispose()


def test_rdl_10_us_002_tc_01_full_seed_scale_ai_compat_and_idempotency(
    temp_migrated_db: sessionmaker[Session],
    tmp_path: Path,
) -> None:
    """RDL-10-US-002-TC-01 (BE-033 + AI-011): Full seed đạt quy mô PI 4.2 & idempotent 2 lần."""
    with temp_migrated_db() as session:
        first = seed_full_sample_data(session, upload_root=tmp_path)
        assert first.devices_created_now == 120
        assert first.devices_skipped_now == 0
        counts_after_first = first.as_table_counts()

        # Quy mô bắt buộc PI 4.2 trên đủ 14 bảng
        assert first.users_total >= 9
        assert first.customers_total >= 65
        assert first.device_models_total >= 12
        assert first.devices_total >= 100
        assert first.device_images_total >= 450
        assert first.inspection_criteria_total == 25
        assert first.inspection_records_total >= 200
        assert first.inspection_details_total == first.inspection_records_total * 25
        assert first.spare_parts_total >= 50
        assert first.part_compatibilities_total >= 100
        assert first.replacement_history_total >= 30
        assert first.sales_invoices_total >= 50
        assert first.warranty_tickets_total >= 50
        assert first.audit_logs_total >= 250

        # Chạy lặp lại lần 2: không lỗi trùng, không vi phạm BR-04, số liệu 14 bảng giữ nguyên
        second = seed_full_sample_data(session, upload_root=tmp_path)
        assert second.devices_created_now == 0
        assert second.devices_skipped_now == 120
        assert second.as_table_counts() == counts_after_first

        # Phủ đủ cả 9 trạng thái vòng đời thiết bị (BR-02)
        status_rows = session.execute(
            select(Device.status, func.count(Device.device_id)).group_by(Device.status)
        ).all()
        status_counts = {str(st): int(cnt) for st, cnt in status_rows}
        assert set(status_counts.keys()) == {st.value for st in DeviceStatus}
        assert all(cnt >= 8 for cnt in status_counts.values())

        # Minh họa BR-01 (Partial Unique Index): có ít nhất 3 số IMEI thu mua lại hợp lệ
        repeated_imeis = session.execute(
            select(Device.imei_1, func.count(Device.device_id))
            .group_by(Device.imei_1)
            .having(func.count(Device.device_id) >= 2)
        ).all()
        assert len(repeated_imeis) >= 3

        # AI-011: 12/12 dòng máy phủ đủ 6 nhóm AI & có đủ linh kiện còn hàng + hết hàng (stock=0)
        parts = list(session.scalars(select(SparePart)).all())
        assert {p.category for p in parts} >= set(REQUIRED_AI_PART_CATEGORIES)

        out_of_stock_parts = [p for p in parts if p.stock_quantity == 0]
        low_stock_parts = [p for p in parts if 0 < p.stock_quantity <= p.min_stock_threshold]
        assert len(out_of_stock_parts) >= 6
        assert {p.category for p in out_of_stock_parts} == set(REQUIRED_AI_PART_CATEGORIES)
        assert len(low_stock_parts) >= 8

        for model_id in FULL_SEED_MODEL_IDS:
            for category in REQUIRED_AI_PART_CATEGORIES:
                rows = PartRepository.search_compatible_spare_parts(
                    session,
                    model_id=model_id,
                    category=category,
                )
                assert len(rows) >= 1, f"Thiếu tương thích AI cho ({model_id}, {category})"
                # Kiểm tra sắp xếp stock_quantity > 0 luôn đứng trước stock_quantity == 0
                seen_zero = False
                for part, _note in rows:
                    if part.stock_quantity == 0:
                        seen_zero = True
                    else:
                        assert not seen_zero, (
                            f"Linh kiện còn hàng {part.part_code} nằm sau linh kiện stock=0"
                        )

        # AI-011: Kiểm tra truy vấn mã IC cụ thể (PMIC, U2/Tristar, Baseband X70 stock=0)
        s24u_bb = PartRepository.search_compatible_spare_parts(
            session,
            model_id="mdl-samsung-s24u-256",
            category="IC_BO_MACH",
            keyword="SDX70",
        )
        assert len(s24u_bb) == 1
        assert s24u_bb[0][0].part_code == "IC-BB-SDX70-01"
        assert s24u_bb[0][0].stock_quantity == 0


def test_rdl_10_us_002_tc_02_data_consistency_br03_br04_br06_and_apis(
    temp_migrated_db: sessionmaker[Session],
    tmp_path: Path,
) -> None:
    """RDL-10-US-002-TC-02: Nhất quán 100% BR-01..BR-06, 3 Triggers, Dashboard & Public Trace."""
    with temp_migrated_db() as session:
        seed_full_sample_data(session, upload_root=tmp_path)

        models_by_id = {m.model_id: m for m in session.scalars(select(DeviceModel)).all()}
        criteria_rows = list(session.scalars(select(InspectionCriterion)).all())
        criteria_rules = {
            c.criteria_id: CriterionRuleBound(
                criteria_id=c.criteria_id,
                min_deduction=c.min_deduction,
                max_deduction=c.max_deduction,
                is_critical=c.is_critical,
            )
            for c in criteria_rows
        }
        parts_by_id = {p.part_id: p for p in session.scalars(select(SparePart)).all()}
        compat_pairs = {
            (c.part_id, c.model_id) for c in session.scalars(select(PartCompatibility)).all()
        }

        devices = list(session.scalars(select(Device)).all())
        devices_by_id = {d.device_id: d for d in devices}

        # 1. Ảnh 4 góc (TR-01) & tệp PNG tồn tại thật + Token QR 64 hex cho nhóm trạng thái đã khóa
        images_by_device: dict[str, list[DeviceImage]] = {}
        for img in session.scalars(select(DeviceImage)).all():
            images_by_device.setdefault(img.device_id, []).append(img)
            rel_path = img.image_url.removeprefix("/uploads/")
            assert (tmp_path / rel_path).is_file(), f"Thiếu file ảnh thật: {img.image_url}"

        required_angles = {
            ImageType.FRONT.value,
            ImageType.BACK.value,
            ImageType.LEFT_EDGE.value,
            ImageType.RIGHT_EDGE.value,
        }
        locked_statuses = {
            DeviceStatus.LOCKED.value,
            DeviceStatus.READY_FOR_SALE.value,
            DeviceStatus.SOLD.value,
            DeviceStatus.IN_WARRANTY.value,
        }

        for device in devices:
            assert re.fullmatch(r"^[0-9]{15}$", device.imei_1)
            if device.imei_2 is not None:
                assert re.fullmatch(r"^[0-9]{15}$", device.imei_2)

            angle_types = {img.image_type for img in images_by_device.get(device.device_id, [])}
            if device.status != DeviceStatus.PENDING_INSPECTION.value:
                assert required_angles <= angle_types, (
                    f"Thiết bị {device.receipt_code} ({device.status}) thiếu ảnh 4 góc"
                )

            if device.status in locked_statuses:
                assert device.qr_code is not None and _QR_HEX_64_RE.fullmatch(device.qr_code)
            else:
                assert device.qr_code is None

        # 2. Kiểm chứng 100% 220 phiếu kiểm định khớp công thức BR-03 & tương thích kho
        details_by_record: dict[str, list[InspectionDetail]] = {}
        for det in session.scalars(select(InspectionDetail)).all():
            details_by_record.setdefault(det.record_id, []).append(det)

        replacements_by_record: dict[str, list[ReplacementHistory]] = {}
        for rep in session.scalars(select(ReplacementHistory)).all():
            replacements_by_record.setdefault(rep.record_id, []).append(rep)
            dev = devices_by_id[rep.device_id]
            assert (rep.part_id, dev.model_id) in compat_pairs

        records = list(session.scalars(select(InspectionRecord)).all())
        locked_records_by_device: dict[str, list[InspectionRecord]] = {}
        for rec in records:
            dev = devices_by_id[rec.device_id]
            model = models_by_id[dev.model_id]
            rec_details = details_by_record.get(rec.record_id, [])
            assert len(rec_details) == 25, f"Phiếu {rec.record_id} không đủ 25 tiêu chí BM-02"

            scoring_inputs: list[ScoringItemInput] = []
            for det in rec_details:
                rule = criteria_rules[det.criteria_id]
                if det.result_status == InspectionResultStatus.PASS.value:
                    assert det.deducted_points == 0
                else:
                    assert rule.min_deduction <= det.deducted_points <= rule.max_deduction
                if det.suggested_part_id is not None:
                    assert (det.suggested_part_id, dev.model_id) in compat_pairs
                part_cost = (
                    parts_by_id[det.suggested_part_id].unit_price
                    if det.suggested_part_id is not None
                    else Decimal("0.00")
                )
                scoring_inputs.append(
                    ScoringItemInput(
                        criteria_id=det.criteria_id,
                        result_status=InspectionResultStatus(det.result_status),
                        deducted_points=det.deducted_points,
                        is_critical=rule.is_critical,
                        part_cost=part_cost,
                    )
                )

            rec_reps = replacements_by_record.get(rec.record_id, [])
            completed_cids = {
                rep.criteria_id
                for rep in rec_reps
                if rep.replaced_by is not None and rep.criteria_id is not None
            }
            initial_pricing = InspectionPricingService.evaluate(
                scoring_inputs,
                base_market_price=model.base_market_price,
                criteria_rules=criteria_rules,
                require_all_criteria=True,
            )
            final_pricing = InspectionPricingService.evaluate(
                scoring_inputs,
                base_market_price=model.base_market_price,
                total_replacement_cost=rec.total_replacement_cost,
                replaced_criteria_ids=completed_cids,
                criteria_rules=criteria_rules,
                require_all_criteria=True,
            )
            assert rec.overall_score == final_pricing.overall_score
            assert rec.overall_grade == final_pricing.overall_grade.value
            assert rec.suggested_price == initial_pricing.suggested_price

            if rec.is_locked:
                assert rec.locked_at is not None
                assert rec.approved_by is not None
                assert rec.final_retail_price is not None and rec.final_retail_price > 0
                locked_records_by_device.setdefault(rec.device_id, []).append(rec)

        for device in devices:
            locked_list = locked_records_by_device.get(device.device_id, [])
            if device.status in locked_statuses:
                assert len(locked_list) == 1
            else:
                assert len(locked_list) == 0

        # 3. Hóa đơn bán lẻ (TR-07) & Bảo hành (TR-08 + Guardrail REPAIRING)
        invoices = list(session.scalars(select(SalesInvoice)).all())
        invoices_by_device = {inv.device_id: inv for inv in invoices}
        expired_count = 0
        active_warranty_count = 0
        today = date.today()
        for inv in invoices:
            dev = devices_by_id[inv.device_id]
            assert dev.status in (DeviceStatus.SOLD.value, DeviceStatus.IN_WARRANTY.value)
            locked_rec = locked_records_by_device[inv.device_id][0]
            expected_months = InspectionPricingService.recommended_warranty_months(
                OverallGrade(locked_rec.overall_grade)
            )
            assert inv.warranty_months == expected_months
            assert inv.warranty_end_date == SalesService.add_calendar_months(
                inv.warranty_start_date,
                inv.warranty_months,
            )
            if inv.warranty_end_date < today:
                expired_count += 1
            else:
                active_warranty_count += 1
        assert expired_count >= 5
        assert active_warranty_count >= 40

        open_statuses = {
            WarrantyTicketStatus.RECEIVED.value,
            WarrantyTicketStatus.DIAGNOSING.value,
            WarrantyTicketStatus.REPAIRING.value,
        }
        open_tickets_by_device: dict[str, int] = {}
        for wt in session.scalars(select(WarrantyTicket)).all():
            assert wt.device_id in invoices_by_device
            assert wt.invoice_id == invoices_by_device[wt.device_id].invoice_id
            dev = devices_by_id[wt.device_id]
            if wt.ticket_status in open_statuses:
                prev_cnt = open_tickets_by_device.get(wt.device_id, 0)
                open_tickets_by_device[wt.device_id] = prev_cnt + 1
                assert dev.status == DeviceStatus.IN_WARRANTY.value
                if wt.ticket_status == WarrantyTicketStatus.REPAIRING.value:
                    assert wt.technician_id is not None
            else:
                assert wt.technician_id is not None
                assert wt.resolution_note is not None and len(wt.resolution_note) >= 15
                assert wt.closed_at is not None

        in_warranty_ids = {
            d.device_id for d in devices if d.status == DeviceStatus.IN_WARRANTY.value
        }
        assert set(open_tickets_by_device.keys()) == in_warranty_ids
        assert all(cnt == 1 for cnt in open_tickets_by_device.values())

        # 4. Cả 3 Trigger BR-04 chặn cứng sửa/xóa phiếu đã khóa ở cả cha & 2 bảng con
        sample_locked_with_rep = next(
            rec
            for rec in records
            if rec.is_locked and replacements_by_record.get(rec.record_id)
        )
        sample_detail = details_by_record[sample_locked_with_rep.record_id][0]
        sample_rep = replacements_by_record[sample_locked_with_rep.record_id][0]
        for sql_stmt, params in (
            (
                "UPDATE inspection_records SET overall_score = 100 WHERE record_id = :id",
                {"id": sample_locked_with_rep.record_id},
            ),
            (
                "UPDATE inspection_details SET deducted_points = 0 WHERE detail_id = :id",
                {"id": sample_detail.detail_id},
            ),
            (
                "UPDATE replacement_history SET quantity = 2 WHERE replacement_id = :id",
                {"id": sample_rep.replacement_id},
            ),
        ):
            with pytest.raises(DBAPIError):
                session.execute(text(sql_stmt), params)
            session.rollback()

        # 5. AuditLog sạch PII & mật khẩu (BR-06)
        for log in session.scalars(select(AuditLog)).all():
            if log.payload_json is not None:
                leaks = _find_forbidden_keys(log.payload_json, _AUDIT_FORBIDDEN_KEYS)
                assert leaks == [], f"Lộ PII/secret trong AuditLog {log.action}: {leaks}"

        # Chọn 1 máy SOLD có QR để gọi Public Trace API
        sold_with_qr = next(
            d for d in devices if d.status == DeviceStatus.SOLD.value and d.qr_code is not None
        )
        sample_qr = sold_with_qr.qr_code
        assert sample_qr is not None

    # 6. Xác minh hoạt động thực tế qua FastAPI (Public Trace 0 PII & Dashboard KPI)
    app = create_app()

    def override_get_db() -> Generator[Session]:
        db = temp_migrated_db()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    try:
        with TestClient(app) as client:
            # Public Trace không cần JWT, 0 PII, đủ 25 tiêu chí & 4 ảnh góc
            trace_res = client.get(f"/api/v1/public/trace/{sample_qr}")
            assert trace_res.status_code == 200
            trace_data = trace_res.json()["data"]
            assert _find_forbidden_keys(trace_data, _PII_FORBIDDEN_KEYS) == []
            assert len(trace_data["inspection_details"]) == 25
            assert len(trace_data["device_images"]) >= 4

            # Admin Dashboard KPI khớp đúng quy mô dữ liệu seed
            login_res = client.post(
                "/api/v1/auth/login",
                json={"username": "admin", "password": "Admin@123", "client_platform": "WEB"},
            )
            assert login_res.status_code == 200
            admin_token = login_res.json()["data"]["access_token"]

            stats_res = client.get(
                "/api/v1/dashboard/stats",
                headers={"Authorization": f"Bearer {admin_token}"},
            )
            assert stats_res.status_code == 200
            kpi = stats_res.json()["data"]["kpi"]
            assert kpi["total_devices"] == 120
            assert kpi["total_inspections"] == 220
            assert kpi["sold_invoices_count"] == 54
            assert kpi["open_warranty_tickets_count"] == 12
            assert kpi["out_of_stock_parts_count"] == 8
            assert kpi["low_stock_parts_count"] >= 15

            # AI-011: Kiểm chứng trực tiếp AI Diagnose (Fallback DB) trên các dòng máy mở rộng
            from app.api.v1.ai import get_ai_llm_client_factory
            from app.services.llm_client import LLMTimeoutError

            class _AlwaysTimeoutClient:
                provider = "gemini"
                model = "gemini-3.5-flash-lite"

                def __enter__(self) -> _AlwaysTimeoutClient:
                    return self

                def __exit__(self, *args: object) -> None:
                    return None

                def generate_turn(self, **kwargs: Any) -> Any:
                    raise LLMTimeoutError("Mô phỏng timeout LLM để kiểm chứng AI-011 Fallback DB")

            app.dependency_overrides[get_ai_llm_client_factory] = lambda: (
                lambda: _AlwaysTimeoutClient()
            )
            tech_login = client.post(
                "/api/v1/auth/login",
                json={
                    "username": "technician",
                    "password": "Tech@123",
                    "client_platform": "ANDROID",
                },
            )
            assert tech_login.status_code == 200
            tech_headers = {"Authorization": f"Bearer {tech_login.json()['data']['access_token']}"}

            with temp_migrated_db() as lookup_db:
                s24u_dev = lookup_db.scalar(
                    select(Device).where(Device.model_id == "mdl-samsung-s24u-256")
                )
                ipad_m2_dev = lookup_db.scalar(
                    select(Device).where(Device.model_id == "mdl-apple-ipadprom2-128")
                )
                xm13_dev = lookup_db.scalar(
                    select(Device).where(Device.model_id == "mdl-xiaomi-13pro-256")
                )
                assert s24u_dev and ipad_m2_dev and xm13_dev

            # Ca 1: Galaxy S24 Ultra mất sóng 5G SDX70 -> cảnh báo hết hàng (stock = 0)
            ai_s24 = client.post(
                "/api/v1/ai/diagnose",
                headers=tech_headers,
                json={
                    "device_id": s24u_dev.device_id,
                    "symptom": "Máy mất sóng 5G, nghi lỗi IC Baseband SDX70 trên mainboard",
                    "focus_criteria_id": "CK22",
                    "preferred_category": "IC_BO_MACH",
                },
            )
            assert ai_s24.status_code == 200
            ai_s24_data = ai_s24.json()["data"]
            assert ai_s24_data["is_fallback"] is True
            assert ai_s24_data["has_out_of_stock_parts"] is True
            assert "IC-BB-SDX70-01" in ai_s24_data["out_of_stock_part_codes"]

            # Ca 2: iPad Pro M2 lỗi cổng sạc -> còn hàng đứng trước hết hàng CHG-IPADPM2-01
            ai_ipad = client.post(
                "/api/v1/ai/diagnose",
                headers=tech_headers,
                json={
                    "device_id": ipad_m2_dev.device_id,
                    "symptom": "Cổng sạc USB-C lỏng, sạc không vào điện",
                    "focus_criteria_id": "CK10",
                    "preferred_category": "CONG_SAC",
                },
            )
            assert ai_ipad.status_code == 200
            ipad_parts = ai_ipad.json()["data"]["suggested_parts"]
            assert len(ipad_parts) == 2
            assert ipad_parts[0]["stock_quantity"] > 0
            assert ipad_parts[1]["part_code"] == "CHG-IPADPM2-01"
            assert ipad_parts[1]["is_out_of_stock"] is True

            # Ca 3: Xiaomi 13 Pro chai pin -> trả đúng nhóm PIN tương thích, không lẫn nhóm khác
            ai_xm13 = client.post(
                "/api/v1/ai/diagnose",
                headers=tech_headers,
                json={
                    "device_id": xm13_dev.device_id,
                    "symptom": "Pin chai nhanh tụt từ 40% về 0%",
                    "focus_criteria_id": "CK08",
                    "preferred_category": "PIN",
                },
            )
            assert ai_xm13.status_code == 200
            xm13_parts = ai_xm13.json()["data"]["suggested_parts"]
            assert len(xm13_parts) >= 1
            assert all(p["category"] == "PIN" for p in xm13_parts)
            assert xm13_parts[0]["part_code"] == "BAT-XM13P-OP6P-01"
    finally:
        app.dependency_overrides.clear()
