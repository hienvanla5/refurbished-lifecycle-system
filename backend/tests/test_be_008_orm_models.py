from collections.abc import Generator
from datetime import date
from decimal import Decimal
from uuid import uuid4

import pytest
from sqlalchemy import UniqueConstraint, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, configure_mappers

from app.db.base import Base
from app.db.session import engine
from app.models import (
    ALL_MODELS,
    AuditLog,
    Customer,
    CustomerType,
    Device,
    DeviceImage,
    DeviceModel,
    DeviceStatus,
    DeviceType,
    ImageType,
    InspectionCriterion,
    InspectionDetail,
    InspectionRecord,
    InspectionResultStatus,
    OverallGrade,
    PartCompatibility,
    PaymentMethod,
    ReplacementHistory,
    SalesInvoice,
    SparePart,
    User,
    UserRole,
    WarrantyTicket,
    WarrantyTicketStatus,
)

EXPECTED_TABLES = {
    "users",
    "customers",
    "device_models",
    "devices",
    "device_images",
    "inspection_criteria",
    "inspection_records",
    "spare_parts",
    "inspection_details",
    "part_compatibilities",
    "replacement_history",
    "sales_invoices",
    "warranty_tickets",
    "audit_logs",
}

EXPECTED_INDEXES = {
    "uq_devices_active_imei1",
    "uq_devices_active_imei2",
    "idx_devices_imei1",
    "idx_devices_imei2",
    "idx_devices_serial",
    "idx_devices_status_created",
    "idx_inspections_device_locked",
    "idx_replacement_device",
    "idx_part_compat_model",
    "idx_spare_parts_low_stock",
    "idx_warranty_open_unique",
}


@pytest.fixture
def pg_schema_session() -> Generator[Session]:
    """Tạo schema PostgreSQL cô lập để test DDL/constraints thực tế mà không làm bẩn public."""
    schema_name = f"test_be008_{uuid4().hex[:12]}"
    with engine.connect() as conn:
        conn.execute(text(f'CREATE SCHEMA "{schema_name}"'))
        conn.execute(text(f'SET search_path TO "{schema_name}"'))
        Base.metadata.create_all(bind=conn)
        conn.commit()
        session = Session(bind=conn)
        try:
            yield session
        finally:
            session.close()
            conn.rollback()
            conn.execute(text("SET search_path TO public"))
            conn.execute(text(f'DROP SCHEMA IF EXISTS "{schema_name}" CASCADE'))
            conn.commit()


def _seed_core_entities(session: Session) -> tuple[User, User, Customer, DeviceModel, SparePart]:
    """Tạo dữ liệu nền tối thiểu phục vụ kiểm thử ràng buộc ORM trên PostgreSQL."""
    sales = User(
        user_id="usr-sales-01",
        username="sales01",
        password_hash="hashed-pw",
        full_name="Nguyễn Văn Bán",
        role=UserRole.SALESPERSON,
    )
    tech = User(
        user_id="usr-tech-01",
        username="tech01",
        password_hash="hashed-pw",
        full_name="Trần Văn Kỹ Thuật",
        role=UserRole.TECHNICIAN,
    )
    seller = Customer(
        customer_id="cus-seller-01",
        full_name="Lê Thị Bán Máy",
        phone_number="0901234567",
        cccd_number="001099000123",
        customer_type=CustomerType.SELLER,
    )
    model = DeviceModel(
        model_id="mdl-ip14p-256",
        device_type=DeviceType.SMARTPHONE,
        brand="Apple",
        model_name="iPhone 14 Pro",
        storage_capacity="256GB",
        base_market_price=Decimal("18500000.00"),
    )
    battery = SparePart(
        part_id="part-bat-ip14p-01",
        part_code="BAT-IP14P-01",
        part_name="Pin iPhone 14 Pro Chính hãng",
        category="BATTERY",
        unit_price=Decimal("1200000.00"),
        stock_quantity=10,
        min_stock_threshold=3,
    )
    criterion = InspectionCriterion(
        criteria_id="CK08",
        group_name="PIN_NGUON",
        criteria_name="Dung lượng & tình trạng pin",
        pass_standard="Pin >= 85% không phồng",
        min_deduction=0,
        max_deduction=10,
        is_critical=False,
        display_order=8,
    )
    session.add_all([sales, tech, seller, model, battery, criterion])
    session.flush()
    return sales, tech, seller, model, battery


def test_be_008_fourteen_orm_models_metadata_and_constraints() -> None:
    """BE-008: Đủ 14 bảng ORM, suggested_part_id, ON DELETE RESTRICT và các index DDL."""
    configure_mappers()
    assert len(ALL_MODELS) == 14
    assert set(Base.metadata.tables.keys()) == EXPECTED_TABLES

    details_table = InspectionDetail.__table__
    assert "suggested_part_id" in details_table.c
    suggested_col = details_table.c.suggested_part_id
    assert suggested_col.nullable is True
    assert {fk.target_fullname for fk in suggested_col.foreign_keys} == {"spare_parts.part_id"}

    devices_table = Device.__table__
    assert not devices_table.c.imei_1.unique
    assert not devices_table.c.imei_2.unique

    all_indexes = {
        idx.name
        for table in Base.metadata.tables.values()
        for idx in table.indexes
        if idx.name is not None
    }
    assert EXPECTED_INDEXES.issubset(all_indexes)

    # TR-10: Mọi khóa ngoại vòng đời trên tất cả bảng đều phải dùng ON DELETE RESTRICT
    fk_count = 0
    for table in Base.metadata.tables.values():
        for fk in table.foreign_keys:
            fk_count += 1
            assert fk.ondelete == "RESTRICT", (
                f"FK {table.name}.{fk.parent.name} -> {fk.target_fullname} "
                f"phải có ON DELETE RESTRICT"
            )
    assert fk_count >= 20

    model_uniques = {
        c.name for c in DeviceModel.__table__.constraints if isinstance(c, UniqueConstraint)
    }
    assert "uq_device_models_brand_name_storage" in model_uniques


def test_be_008_postgresql_partial_imei_and_check_constraints(
    pg_schema_session: Session,
) -> None:
    """BE-008 / BR-01: Kiểm tra Partial Unique IMEI và CHECK regex 15 chữ số trên PostgreSQL."""
    sales, _, seller, model, _ = _seed_core_entities(pg_schema_session)
    pg_schema_session.commit()

    # Từ chối IMEI không đủ 15 chữ số
    bad_device = Device(
        device_id="dev-bad-imei",
        receipt_code="REC-20261201-0001",
        model_id=model.model_id,
        seller_id=seller.customer_id,
        received_by=sales.user_id,
        imei_1="12345",
    )
    pg_schema_session.add(bad_device)
    with pytest.raises(IntegrityError):
        pg_schema_session.flush()
    pg_schema_session.rollback()

    # Máy cũ đã SOLD được phép thu mua lại cùng imei_1
    sold_device = Device(
        device_id="dev-sold-old",
        receipt_code="REC-20261101-0001",
        model_id=model.model_id,
        seller_id=seller.customer_id,
        received_by=sales.user_id,
        imei_1="353912345678901",
        status=DeviceStatus.SOLD,
    )
    active_device = Device(
        device_id="dev-active-1",
        receipt_code="REC-20261201-0002",
        model_id=model.model_id,
        seller_id=seller.customer_id,
        received_by=sales.user_id,
        imei_1="353912345678901",
        status=DeviceStatus.INSPECTING,
    )
    pg_schema_session.add_all([sold_device, active_device])
    pg_schema_session.commit()

    # Nhưng không thể mở thêm máy thứ 2 cùng imei_1 khi máy kia đang INSPECTING
    duplicate_active = Device(
        device_id="dev-active-2",
        receipt_code="REC-20261201-0003",
        model_id=model.model_id,
        seller_id=seller.customer_id,
        received_by=sales.user_id,
        imei_1="353912345678901",
        status=DeviceStatus.PENDING_INSPECTION,
    )
    pg_schema_session.add(duplicate_active)
    with pytest.raises(IntegrityError):
        pg_schema_session.flush()
    pg_schema_session.rollback()

    # CHECK constraints: giá âm trên kho hoặc điểm ngoài [0, 100] phải bị PostgreSQL từ chối
    bad_part = SparePart(
        part_code="BAD-PRICE",
        part_name="Linh kiện giá âm",
        category="OTHER",
        unit_price=Decimal("-1000.00"),
    )
    pg_schema_session.add(bad_part)
    with pytest.raises(IntegrityError):
        pg_schema_session.flush()
    pg_schema_session.rollback()


def test_rdl_01_us_001_tc_02_on_delete_restrict_and_relationships(
    pg_schema_session: Session,
) -> None:
    """RDL-01-US-001-TC-02: Lưu đủ 14 bảng và chặn DELETE vật lý ON DELETE RESTRICT."""
    sales, tech, seller, model, battery = _seed_core_entities(pg_schema_session)
    buyer = Customer(
        customer_id="cus-buyer-01",
        full_name="Phạm Minh Mua",
        phone_number="0987654321",
        customer_type=CustomerType.BUYER,
    )
    device = Device(
        device_id="dev-flow-01",
        receipt_code="REC-20261201-0010",
        model_id=model.model_id,
        seller_id=seller.customer_id,
        received_by=sales.user_id,
        imei_1="359900112233445",
        qr_code="a" * 64,
        specs_json={"ram": "6GB", "battery_design_mah": 3200},
        status=DeviceStatus.SOLD,
    )
    image = DeviceImage(
        device_id=device.device_id,
        image_type=ImageType.FRONT,
        image_url="/uploads/dev-flow-01-front.jpg",
        uploaded_by=sales.user_id,
    )
    compat = PartCompatibility(
        part_id=battery.part_id,
        model_id=model.model_id,
        technical_note="Khớp chuẩn chân pin iPhone 14 Pro",
    )
    record = InspectionRecord(
        record_id="rec-flow-01",
        device_id=device.device_id,
        technician_id=tech.user_id,
        approved_by=sales.user_id,
        overall_score=92,
        overall_grade=OverallGrade.B,
        total_replacement_cost=Decimal("1200000.00"),
        suggested_price=Decimal("15820000.00"),
        final_retail_price=Decimal("16500000.00"),
        seller_agreed=True,
        is_locked=True,
    )
    detail = InspectionDetail(
        record_id=record.record_id,
        criteria_id="CK08",
        result_status=InspectionResultStatus.FAIL_REPLACE,
        deducted_points=8,
        suggested_part_id=battery.part_id,
        note="Pin xuống còn 79%, đề xuất thay mới",
    )
    replacement = ReplacementHistory(
        device_id=device.device_id,
        record_id=record.record_id,
        part_id=battery.part_id,
        criteria_id="CK08",
        quantity=1,
        unit_cost_snapshot=battery.unit_price,
        approved_by=sales.user_id,
        replaced_by=tech.user_id,
    )
    invoice = SalesInvoice(
        invoice_id="inv-flow-01",
        invoice_code="INV-20261201-0001",
        device_id=device.device_id,
        buyer_id=buyer.customer_id,
        salesperson_id=sales.user_id,
        sale_price=Decimal("16500000.00"),
        payment_method=PaymentMethod.BANK_TRANSFER,
        warranty_months=6,
        warranty_start_date=date(2026, 12, 1),
        warranty_end_date=date(2027, 6, 1),
    )
    ticket = WarrantyTicket(
        ticket_code="WAR-20261201-0001",
        device_id=device.device_id,
        invoice_id=invoice.invoice_id,
        received_by=sales.user_id,
        technician_id=tech.user_id,
        issue_description="Kiểm tra loa rè sau 1 tuần sử dụng",
        ticket_status=WarrantyTicketStatus.RECEIVED,
    )
    audit = AuditLog(
        actor_id=sales.user_id,
        action="CREATE_INVOICE",
        entity_name="sales_invoices",
        entity_id=invoice.invoice_id,
        payload_json={"invoice_code": "INV-20261201-0001"},
    )
    pg_schema_session.add_all(
        [buyer, device, image, compat, record, detail, replacement, invoice, ticket, audit]
    )
    pg_schema_session.commit()

    # Kiểm tra navigation relationships từ ORM
    pg_schema_session.expire_all()
    loaded_device = pg_schema_session.get(Device, device.device_id)
    assert loaded_device is not None
    assert loaded_device.device_model.model_name == "iPhone 14 Pro"
    assert loaded_device.inspection_records[0].details[0].suggested_part_id == battery.part_id
    assert loaded_device.sales_invoice is not None
    assert loaded_device.warranty_tickets[0].ticket_code == "WAR-20261201-0001"

    # TR-08: Chặn mở 2 phiếu bảo hành đang xử lý cho cùng thiết bị
    dup_ticket = WarrantyTicket(
        ticket_code="WAR-20261201-0002",
        device_id=device.device_id,
        invoice_id=invoice.invoice_id,
        received_by=sales.user_id,
        issue_description="Phiếu mở trùng",
        ticket_status=WarrantyTicketStatus.DIAGNOSING,
    )
    pg_schema_session.add(dup_ticket)
    with pytest.raises(IntegrityError):
        pg_schema_session.flush()
    pg_schema_session.rollback()

    # RDL-01-US-001-TC-02: Từ chối DELETE vật lý khi bị tham chiếu (ON DELETE RESTRICT)
    loaded_device = pg_schema_session.get(Device, device.device_id)
    assert loaded_device is not None
    pg_schema_session.delete(loaded_device)
    with pytest.raises(IntegrityError):
        pg_schema_session.flush()
    pg_schema_session.rollback()

    loaded_part = pg_schema_session.get(SparePart, battery.part_id)
    assert loaded_part is not None
    pg_schema_session.delete(loaded_part)
    with pytest.raises(IntegrityError):
        pg_schema_session.flush()
    pg_schema_session.rollback()
