from collections.abc import Generator
from datetime import date, datetime, timedelta
from decimal import Decimal
from typing import Any
from uuid import uuid4

import pytest
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select, text
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session, sessionmaker

from alembic import command
from app.core.config import BACKEND_DIR, settings
from app.db.seed import seed_base_data
from app.db.seed_inventory import seed_early_inventory_data
from app.db.session import get_db
from app.main import create_app
from app.models import (
    Customer,
    CustomerType,
    Device,
    DeviceModel,
    DeviceStatus,
    InspectionCriterion,
    InspectionDetail,
    InspectionRecord,
    InspectionResultStatus,
    OverallGrade,
    PaymentMethod,
    ReplacementHistory,
    SalesInvoice,
    SparePart,
    User,
    WarrantyTicket,
    WarrantyTicketStatus,
)

FORBIDDEN_PII_KEYS = {
    "full_name",
    "phone_number",
    "cccd_number",
    "address",
    "seller_id",
    "buyer_id",
}


def _assert_no_pii_recursive(payload: Any, path: str = "root") -> None:
    if isinstance(payload, dict):
        for key, value in payload.items():
            assert key not in FORBIDDEN_PII_KEYS, f"PII key leaked at {path}.{key}"
            _assert_no_pii_recursive(value, f"{path}.{key}")
    elif isinstance(payload, list):
        for idx, item in enumerate(payload):
            _assert_no_pii_recursive(item, f"{path}[{idx}]")


@pytest.fixture
def dashboard_test_context() -> Generator[tuple[TestClient, sessionmaker[Session]]]:
    """Khởi tạo DB PostgreSQL tạm đã migrate & seed nền cho BE-031 (RDL-09-US-001)."""
    base_url = make_url(settings.DATABASE_URL)
    admin_url = base_url.set(database="postgres")
    temp_db_name = f"test_be031_{uuid4().hex[:12]}"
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
    with session_factory() as seed_session:
        seed_base_data(seed_session)
        seed_early_inventory_data(seed_session)

    app = create_app()

    def override_get_db() -> Generator[Session]:
        db = session_factory()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db

    try:
        with TestClient(app) as client:
            yield client, session_factory
    finally:
        app.dependency_overrides.clear()
        temp_engine.dispose()
        with admin_engine.connect() as conn:
            conn.execute(text(f'DROP DATABASE IF EXISTS "{temp_db_name}" WITH (FORCE)'))
        admin_engine.dispose()


def _login(
    client: TestClient,
    username: str,
    password: str,
    client_platform: str | None = None,
) -> str:
    body: dict[str, str] = {"username": username, "password": password}
    if client_platform is not None:
        body["client_platform"] = client_platform
    response = client.post("/api/v1/auth/login", json=body)
    assert response.status_code == 200, response.text
    return str(response.json()["data"]["access_token"])


def _seed_operational_dataset(db: Session) -> dict[str, Any]:
    """Tạo dữ liệu vận hành phủ đủ 9 trạng thái, 4 hạng, lỗi BM-02, hóa đơn, bảo hành & kho."""
    admin = db.scalar(select(User).where(User.username == "admin"))
    sales = db.scalar(select(User).where(User.username == "salesperson"))
    tech = db.scalar(select(User).where(User.username == "technician"))
    model = db.scalar(select(DeviceModel).limit(1))
    criteria = list(
        db.scalars(
            select(InspectionCriterion).order_by(InspectionCriterion.display_order.asc())
        ).all()
    )
    assert admin is not None and sales is not None and tech is not None
    assert model is not None and len(criteria) == 25

    seller = Customer(
        customer_id=f"cust-sell-{uuid4().hex[:8]}",
        full_name="Nguyễn Văn Bán",
        phone_number="0901234567",
        cccd_number="001098123456",
        customer_type=CustomerType.SELLER.value,
        address="123 Đường Mẫu, Hà Nội",
    )
    buyer = Customer(
        customer_id=f"cust-buy-{uuid4().hex[:8]}",
        full_name="Trần Thị Mua",
        phone_number="0912345678",
        cccd_number="001099654321",
        customer_type=CustomerType.BUYER.value,
        address="456 Đường Khách, Hà Nội",
    )
    db.add_all([seller, buyer])
    db.flush()

    # Tạo 9 thiết bị phủ đủ 9 trạng thái BR-02 + thêm 1 máy SOLD nữa (tổng 10 máy)
    # 8 máy tạo trong tháng 11/2026 (2026-11-10..2026-11-20), 2 máy tạo sớm hơn (2026-10-05)
    base_nov = datetime(2026, 11, 15, 10, 0, 0)
    base_oct = datetime(2026, 10, 5, 10, 0, 0)

    device_specs: list[tuple[DeviceStatus, datetime, str]] = [
        (DeviceStatus.PENDING_INSPECTION, base_nov, "351000000000001"),
        (DeviceStatus.INSPECTING, base_nov, "351000000000002"),
        (DeviceStatus.WAITING_APPROVAL, base_nov, "351000000000003"),
        (DeviceStatus.REFURBISHING, base_nov, "351000000000004"),
        (DeviceStatus.LOCKED, base_nov, "351000000000005"),
        (DeviceStatus.READY_FOR_SALE, base_nov, "351000000000006"),
        (DeviceStatus.SOLD, base_nov + timedelta(days=1), "351000000000007"),
        (DeviceStatus.IN_WARRANTY, base_nov + timedelta(days=2), "351000000000008"),
        (DeviceStatus.RETURNED_TO_SELLER, base_oct, "351000000000009"),
        (DeviceStatus.SOLD, base_oct, "351000000000010"),
    ]
    devices: list[Device] = []
    for idx, (dev_status, created_at, imei_1) in enumerate(device_specs, start=1):
        dev = Device(
            device_id=f"dev-dash-{idx:02d}",
            receipt_code=f"REC-20261115-{idx:04d}",
            model_id=model.model_id,
            seller_id=seller.customer_id,
            received_by=sales.user_id,
            imei_1=imei_1,
            color="Đen không gian",
            status=dev_status.value,
            created_at=created_at,
            updated_at=created_at,
        )
        devices.append(dev)
    db.add_all(devices)
    db.flush()

    # 4 phiếu kiểm định đủ 4 hạng A(96), B(84), C(68), REJECTED(40)
    # Phiếu 1..3 ở tháng 11, phiếu 4 (REJECTED) ở tháng 10
    records_spec: list[
        tuple[str, Device, OverallGrade, int, datetime, dict[str, tuple[str, int]]]
    ] = [
        (
            "rec-dash-a",
            devices[6],
            OverallGrade.A,
            96,
            base_nov,
            {"CK01": (InspectionResultStatus.DEGRADED.value, 4)},
        ),
        (
            "rec-dash-b",
            devices[7],
            OverallGrade.B,
            84,
            base_nov + timedelta(days=1),
            {
                "CK08": (InspectionResultStatus.FAIL_REPLACE.value, 8),
                "CK04": (InspectionResultStatus.DEGRADED.value, 8),
            },
        ),
        (
            "rec-dash-c",
            devices[5],
            OverallGrade.C,
            68,
            base_nov + timedelta(days=2),
            {
                "CK08": (InspectionResultStatus.DEGRADED.value, 4),
                "CK12": (InspectionResultStatus.FAIL_REPLACE.value, 12),
                "CK04": (InspectionResultStatus.DEGRADED.value, 16),
            },
        ),
        (
            "rec-dash-rej",
            devices[8],
            OverallGrade.REJECTED,
            40,
            base_oct,
            {
                "CK25": (InspectionResultStatus.FAIL_REPLACE.value, 40),
                "CK01": (InspectionResultStatus.DEGRADED.value, 20),
            },
        ),
    ]
    for record_id, dev, grade, score, rec_dt, overrides in records_spec:
        rec = InspectionRecord(
            record_id=record_id,
            device_id=dev.device_id,
            technician_id=tech.user_id,
            overall_score=score,
            overall_grade=grade.value,
            total_replacement_cost=Decimal("0.00"),
            suggested_price=Decimal("10000000.00"),
            is_locked=False,
            created_at=rec_dt,
        )
        db.add(rec)
        db.flush()
        for crit in criteria:
            res_status, deducted = overrides.get(
                crit.criteria_id,
                (InspectionResultStatus.PASS.value, 0),
            )
            db.add(
                InspectionDetail(
                    detail_id=f"det-{record_id}-{crit.criteria_id}",
                    record_id=record_id,
                    criteria_id=crit.criteria_id,
                    result_status=res_status,
                    deducted_points=deducted,
                )
            )
    db.flush()

    # 3 hóa đơn bán lẻ: 2 ở tháng 11 (CASH 15M + BANK_TRANSFER 12.5M), 1 ở tháng 10 (CARD 9.5M)
    inv_1 = SalesInvoice(
        invoice_id="inv-dash-01",
        invoice_code="INV-20261116-0001",
        device_id=devices[6].device_id,
        buyer_id=buyer.customer_id,
        salesperson_id=sales.user_id,
        sale_price=Decimal("15000000.00"),
        payment_method=PaymentMethod.CASH.value,
        warranty_months=12,
        warranty_start_date=date(2026, 11, 16),
        warranty_end_date=date(2027, 11, 16),
        sold_at=datetime(2026, 11, 16, 14, 0, 0),
    )
    inv_2 = SalesInvoice(
        invoice_id="inv-dash-02",
        invoice_code="INV-20261117-0002",
        device_id=devices[7].device_id,
        buyer_id=buyer.customer_id,
        salesperson_id=sales.user_id,
        sale_price=Decimal("12500000.00"),
        payment_method=PaymentMethod.BANK_TRANSFER.value,
        warranty_months=6,
        warranty_start_date=date(2026, 11, 17),
        warranty_end_date=date(2027, 5, 17),
        sold_at=datetime(2026, 11, 17, 15, 30, 0),
    )
    inv_3 = SalesInvoice(
        invoice_id="inv-dash-03",
        invoice_code="INV-20261005-0003",
        device_id=devices[9].device_id,
        buyer_id=buyer.customer_id,
        salesperson_id=sales.user_id,
        sale_price=Decimal("9500000.00"),
        payment_method=PaymentMethod.CARD.value,
        warranty_months=3,
        warranty_start_date=date(2026, 10, 5),
        warranty_end_date=date(2027, 1, 5),
        sold_at=datetime(2026, 10, 5, 16, 0, 0),
    )
    db.add_all([inv_1, inv_2, inv_3])
    db.flush()

    # 2 phiếu bảo hành: 1 đang mở (DIAGNOSING, tháng 11), 1 đã đóng (COMPLETED, tháng 10)
    wt_open = WarrantyTicket(
        ticket_id="war-dash-01",
        ticket_code="WAR-20261118-0001",
        device_id=devices[7].device_id,
        invoice_id=inv_2.invoice_id,
        received_by=sales.user_id,
        technician_id=tech.user_id,
        issue_description="Pin tụt nhanh sau 2 ngày sử dụng",
        ticket_status=WarrantyTicketStatus.DIAGNOSING.value,
        created_at=datetime(2026, 11, 18, 9, 0, 0),
    )
    wt_closed = WarrantyTicket(
        ticket_id="war-dash-02",
        ticket_code="WAR-20261010-0002",
        device_id=devices[9].device_id,
        invoice_id=inv_3.invoice_id,
        received_by=sales.user_id,
        technician_id=tech.user_id,
        issue_description="Loa thoại rè nhẹ",
        ticket_status=WarrantyTicketStatus.COMPLETED.value,
        resolution_note="Đã vệ sinh và thay màng loa thoại",
        created_at=datetime(2026, 10, 10, 11, 0, 0),
        closed_at=datetime(2026, 10, 11, 15, 0, 0),
    )
    db.add_all([wt_open, wt_closed])
    db.flush()

    # 1 bản ghi lịch sử thay thế linh kiện trong tháng 11 để kiểm chứng total_replacement_cost
    any_part = db.scalar(select(SparePart).limit(1))
    assert any_part is not None
    db.add(
        ReplacementHistory(
            replacement_id="rep-dash-01",
            device_id=devices[7].device_id,
            record_id="rec-dash-b",
            part_id=any_part.part_id,
            criteria_id="CK08",
            quantity=2,
            unit_cost_snapshot=Decimal("650000.00"),
            approved_by=admin.user_id,
            replaced_by=tech.user_id,
            replaced_at=datetime(2026, 11, 16, 11, 0, 0),
        )
    )
    db.commit()

    low_parts = list(
        db.scalars(
            select(SparePart).where(SparePart.stock_quantity <= SparePart.min_stock_threshold)
        ).all()
    )
    out_parts = [p for p in low_parts if p.stock_quantity == 0]
    return {
        "expected_low_stock_total": len(low_parts),
        "expected_out_of_stock_total": len(out_parts),
    }


def test_rdl_09_us_001_tc_01_admin_dashboard_stats_aggregation_and_date_filters(
    dashboard_test_context: tuple[TestClient, sessionmaker[Session]],
) -> None:
    """RDL-09-US-001-TC-01: Tổng hợp đúng 9 trạng thái, 4 hạng, nhóm lỗi BM-02, tồn thấp & DT."""
    client, session_factory = dashboard_test_context
    admin_token = _login(client, "admin", "Admin@123", "WEB")
    headers = {"Authorization": f"Bearer {admin_token}"}

    # 1. Trước khi thêm thiết bị/hóa đơn: không lỗi chia cho 0 trên CSDL sạch
    empty_res = client.get("/api/v1/dashboard/stats", headers=headers)
    assert empty_res.status_code == 200, empty_res.text
    empty_data = empty_res.json()["data"]
    assert empty_data["kpi"]["total_devices"] == 0
    assert empty_data["kpi"]["total_inspections"] == 0
    assert empty_data["kpi"]["average_inspection_score"] is None
    assert empty_data["kpi"]["pass_rate_percent"] == 0.0
    assert Decimal(empty_data["kpi"]["total_revenue"]) == Decimal("0.00")
    assert len(empty_data["status_counts"]) == 9
    assert len(empty_data["grade_counts"]) == 4
    assert len(empty_data["criteria_group_failure_rates"]) >= 7
    assert empty_data["revenue_series"] == []

    # 2. Nạp bộ dữ liệu vận hành phủ đủ 9 trạng thái, 4 hạng, hóa đơn, bảo hành & kho
    with session_factory() as db:
        expected_stock = _seed_operational_dataset(db)

    full_res = client.get("/api/v1/dashboard/stats", headers=headers)
    assert full_res.status_code == 200, full_res.text
    body = full_res.json()
    assert body["success"] is True
    assert body["code"] == 200
    data = body["data"]

    # Đảm bảo 0 PII trong toàn bộ JSON response
    _assert_no_pii_recursive(data)

    # Kiểm tra 9 trạng thái BR-02 đầy đủ
    assert set(data["status_counts"].keys()) == {st.value for st in DeviceStatus}
    assert data["kpi"]["total_devices"] == 10
    assert data["kpi"]["in_progress_devices"] == 5
    assert data["kpi"]["ready_for_sale_devices"] == 1
    assert data["kpi"]["sold_devices"] == 2
    assert data["kpi"]["in_warranty_devices"] == 1
    assert data["kpi"]["returned_to_seller_devices"] == 1
    assert sum(item["count"] for item in data["status_breakdown"]) == 10

    # Kiểm tra 4 hạng chất lượng & điểm trung bình (96+84+68+40)/4 = 72.0
    assert data["kpi"]["total_inspections"] == 4
    assert data["kpi"]["average_inspection_score"] == 72.0
    assert data["kpi"]["pass_rate_percent"] == 75.0
    assert data["kpi"]["rejected_rate_percent"] == 25.0
    assert data["grade_counts"] == {"A": 1, "B": 1, "C": 1, "REJECTED": 1}

    # Kiểm tra tỷ lệ lỗi từng nhóm BM-02
    groups_by_name = {g["group_name"]: g for g in data["criteria_group_failure_rates"]}
    assert len(groups_by_name) == 8
    # Pin & Sạc (4 tiêu chí x 4 phiếu = 16 lượt): 2 lượt lỗi (1 DEGRADED + 1 FAIL_REPLACE)
    pin_group = groups_by_name["Pin & Sạc"]
    assert pin_group["total_checks"] == 16
    assert pin_group["degraded_count"] == 1
    assert pin_group["fail_replace_count"] == 1
    assert pin_group["defect_count"] == 2
    assert pin_group["defect_rate_percent"] == 12.5
    assert pin_group["affected_records_count"] == 2
    assert pin_group["affected_records_rate_percent"] == 50.0
    # Bo mạch chính (1 tiêu chí x 4 phiếu = 4 lượt): 1 lượt FAIL_REPLACE
    mb_group = groups_by_name["Bo mạch chính"]
    assert mb_group["total_checks"] == 4
    assert mb_group["fail_replace_count"] == 1
    assert mb_group["defect_rate_percent"] == 25.0

    # Kiểm tra doanh thu toàn kỳ (15M + 12.5M + 9.5M = 37M), bảo hành & chi phí thay
    assert data["kpi"]["sold_invoices_count"] == 3
    assert Decimal(data["kpi"]["total_revenue"]) == Decimal("37000000.00")
    assert Decimal(data["kpi"]["total_replacement_cost"]) == Decimal("1300000.00")
    assert data["kpi"]["open_warranty_tickets_count"] == 1
    assert data["kpi"]["total_warranty_tickets_in_period"] == 2
    assert data["revenue_granularity"] == "day"
    assert len(data["revenue_series"]) == 3

    # Kiểm tra cảnh báo linh kiện tồn thấp (Partial Index idx_spare_parts_low_stock)
    assert data["low_stock_total"] == expected_stock["expected_low_stock_total"]
    assert data["out_of_stock_total"] == expected_stock["expected_out_of_stock_total"]
    assert data["low_stock_total"] >= 1
    assert data["out_of_stock_total"] >= 1
    # Sắp xếp hết hàng (stock=0) lên đầu tiên
    assert data["low_stock_parts"][0]["stock_quantity"] == 0
    assert data["low_stock_parts"][0]["stock_warning_level"] == "OUT_OF_STOCK"

    # 3. Kiểm tra lọc theo khoảng ngày tháng 11/2026 (loại bỏ dữ liệu tháng 10)
    nov_res = client.get(
        "/api/v1/dashboard/stats",
        headers=headers,
        params={"date_from": "2026-11-01", "date_to": "2026-11-30"},
    )
    assert nov_res.status_code == 200, nov_res.text
    nov_data = nov_res.json()["data"]
    assert nov_data["period"]["is_filtered"] is True
    assert nov_data["kpi"]["total_devices"] == 8
    assert nov_data["kpi"]["returned_to_seller_devices"] == 0
    assert nov_data["kpi"]["total_inspections"] == 3
    assert nov_data["grade_counts"]["REJECTED"] == 0
    assert nov_data["kpi"]["pass_rate_percent"] == 100.0
    assert nov_data["kpi"]["sold_invoices_count"] == 2
    assert Decimal(nov_data["kpi"]["total_revenue"]) == Decimal("27500000.00")
    assert nov_data["kpi"]["total_warranty_tickets_in_period"] == 1
    assert nov_data["kpi"]["open_warranty_tickets_count"] == 1

    # 4. Kiểm tra tự động chuyển gom theo tháng khi khoảng lọc > 62 ngày
    quarter_res = client.get(
        "/api/v1/dashboard/stats",
        headers=headers,
        params={"date_from": "2026-09-01", "date_to": "2026-12-31"},
    )
    assert quarter_res.status_code == 200, quarter_res.text
    quarter_data = quarter_res.json()["data"]
    assert quarter_data["revenue_granularity"] == "month"
    assert [point["bucket_key"] for point in quarter_data["revenue_series"]] == [
        "2026-10",
        "2026-11",
    ]


def test_rdl_09_us_001_tc_02_rbac_and_invalid_date_range(
    dashboard_test_context: tuple[TestClient, sessionmaker[Session]],
) -> None:
    """RDL-09-US-001-TC-02: Chặn TECHNICIAN/SALESPERSON (403), chưa đăng nhập (401) & ngày sai."""
    client, _ = dashboard_test_context

    # 1. Chưa đăng nhập -> 401
    unauth_res = client.get("/api/v1/dashboard/stats")
    assert unauth_res.status_code == 401

    # 2. TECHNICIAN -> 403 (TC-02 chính thức)
    tech_token = _login(client, "technician", "Tech@123", "ANDROID")
    tech_res = client.get(
        "/api/v1/dashboard/stats",
        headers={"Authorization": f"Bearer {tech_token}"},
    )
    assert tech_res.status_code == 403
    assert tech_res.json()["success"] is False

    # 3. SALESPERSON -> 403
    sales_token = _login(client, "salesperson", "Sales@123", "WEB")
    sales_res = client.get(
        "/api/v1/dashboard/stats",
        headers={"Authorization": f"Bearer {sales_token}"},
    )
    assert sales_res.status_code == 403
    assert sales_res.json()["success"] is False

    # 4. ADMIN truyền date_from > date_to -> 422 JSON Envelope chuẩn
    admin_token = _login(client, "admin", "Admin@123", "WEB")
    bad_range_res = client.get(
        "/api/v1/dashboard/stats",
        headers={"Authorization": f"Bearer {admin_token}"},
        params={"date_from": "2026-12-10", "date_to": "2026-12-01"},
    )
    assert bad_range_res.status_code == 422
    bad_body = bad_range_res.json()
    assert bad_body["success"] is False
    assert bad_body["code"] == 422
    assert "Ngày bắt đầu" in bad_body["message"]
