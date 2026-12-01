from collections.abc import Generator
from uuid import uuid4

import pytest
from alembic.config import Config
from sqlalchemy import create_engine, inspect, text
from sqlalchemy.engine import Engine, make_url
from sqlalchemy.exc import IntegrityError, InternalError, ProgrammingError

from alembic import command
from app.core.config import BACKEND_DIR, settings

EXPECTED_CORE_TABLES = {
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

EXPECTED_TRIGGERS = {
    "trg_lock_inspection_records": "inspection_records",
    "trg_lock_inspection_details": "inspection_details",
    "trg_lock_replacement_history": "replacement_history",
}


def _make_alembic_config(db_url: str) -> Config:
    """Tạo đối tượng Alembic Config trỏ tới backend/alembic.ini với URL chỉ định."""
    cfg = Config(str(BACKEND_DIR / "alembic.ini"))
    cfg.set_main_option("script_location", str(BACKEND_DIR / "alembic"))
    cfg.set_main_option("sqlalchemy.url", db_url)
    return cfg


@pytest.fixture
def isolated_pg_alembic_db() -> Generator[tuple[Engine, Config]]:
    """Tạo PostgreSQL DB rỗng tạm thời và chạy cleanup hoàn toàn sau test."""
    base_url = make_url(settings.DATABASE_URL)
    admin_url = base_url.set(database="postgres")
    temp_db_name = f"test_be009_{uuid4().hex[:12]}"
    temp_url = base_url.set(database=temp_db_name).render_as_string(hide_password=False)

    admin_engine = create_engine(admin_url, isolation_level="AUTOCOMMIT", future=True)
    with admin_engine.connect() as conn:
        conn.execute(text(f'CREATE DATABASE "{temp_db_name}"'))

    temp_engine = create_engine(temp_url, future=True)
    alembic_cfg = _make_alembic_config(temp_url)
    try:
        yield temp_engine, alembic_cfg
    finally:
        temp_engine.dispose()
        with admin_engine.connect() as conn:
            conn.execute(text(f'DROP DATABASE IF EXISTS "{temp_db_name}" WITH (FORCE)'))
        admin_engine.dispose()


def _seed_locked_flow_sql(engine: Engine) -> None:
    """Nạp 1 ca thiết bị + phiếu kiểm định + chi tiết + thay thế + hóa đơn bằng SQL thuần."""
    with engine.begin() as conn:
        conn.execute(
            text(
                """
                INSERT INTO users (user_id, username, password_hash, full_name, role)
                VALUES
                    ('u-sales', 'sales', 'hash', 'Sales User', 'SALESPERSON'),
                    ('u-tech', 'tech', 'hash', 'Tech User', 'TECHNICIAN'),
                    ('u-admin', 'admin', 'hash', 'Admin User', 'ADMIN');

                INSERT INTO customers (customer_id, full_name, phone_number, customer_type)
                VALUES
                    ('c-seller', 'Seller A', '0901111222', 'SELLER'),
                    ('c-buyer', 'Buyer B', '0903333444', 'BUYER');

                INSERT INTO device_models (
                    model_id, device_type, brand, model_name, storage_capacity, base_market_price
                )
                VALUES ('m-ip14', 'SMARTPHONE', 'Apple', 'iPhone 14', '128GB', 15000000.00);

                INSERT INTO inspection_criteria (
                    criteria_id, group_name, criteria_name, pass_standard,
                    min_deduction, max_deduction, is_critical, display_order
                )
                VALUES ('CK08', 'PIN_NGUON', 'Pin', '>= 85%', 0, 10, FALSE, 8);

                INSERT INTO spare_parts (
                    part_id, part_code, part_name, category, unit_price, stock_quantity
                )
                VALUES ('p-bat-14', 'BAT-14', 'Pin iPhone 14', 'BATTERY', 900000.00, 5);

                INSERT INTO devices (
                    device_id, receipt_code, model_id, seller_id, received_by, imei_1, status
                )
                VALUES (
                    'd-001', 'REC-20261201-0001', 'm-ip14', 'c-seller', 'u-sales',
                    '353900000000001', 'SOLD'
                );

                INSERT INTO inspection_records (
                    record_id, device_id, technician_id, approved_by,
                    overall_score, overall_grade, is_locked
                )
                VALUES ('rec-001', 'd-001', 'u-tech', 'u-admin', 92, 'B', FALSE);

                INSERT INTO inspection_details (
                    detail_id, record_id, criteria_id, result_status,
                    deducted_points, suggested_part_id, note
                )
                VALUES (
                    'det-001', 'rec-001', 'CK08', 'FAIL_REPLACE',
                    8, 'p-bat-14', 'Pin chai 79%'
                );

                INSERT INTO replacement_history (
                    replacement_id, device_id, record_id, part_id, criteria_id,
                    quantity, unit_cost_snapshot, approved_by, replaced_by
                )
                VALUES (
                    'rep-001', 'd-001', 'rec-001', 'p-bat-14', 'CK08',
                    1, 900000.00, 'u-admin', 'u-tech'
                );

                INSERT INTO sales_invoices (
                    invoice_id, invoice_code, device_id, buyer_id, salesperson_id,
                    sale_price, payment_method, warranty_months,
                    warranty_start_date, warranty_end_date
                )
                VALUES (
                    'inv-001', 'INV-20261201-0001', 'd-001', 'c-buyer', 'u-sales',
                    14500000.00, 'CASH', 6, '2026-12-01', '2027-06-01'
                );
                """
            )
        )


def test_rdl_01_us_001_tc_01_alembic_upgrade_creates_14_tables_indexes_triggers(
    isolated_pg_alembic_db: tuple[Engine, Config],
) -> None:
    """RDL-01-US-001-TC-01: Alembic tạo đủ 14 bảng, Partial IMEI, 6+ Index & 3 Triggers."""
    temp_engine, cfg = isolated_pg_alembic_db

    # Given: PostgreSQL trống chưa có bảng nào
    assert inspect(temp_engine).get_table_names(schema="public") == []

    # When: Chạy Alembic upgrade head
    command.upgrade(cfg, "head")

    # Then: Đủ 14 bảng nghiệp vụ + alembic_version, không còn drift autogenerate
    tables = set(inspect(temp_engine).get_table_names(schema="public"))
    assert EXPECTED_CORE_TABLES.issubset(tables)
    assert "alembic_version" in tables
    command.check(cfg)

    with temp_engine.connect() as conn:
        # Kiểm tra cột suggested_part_id
        col_row = conn.execute(
            text(
                "SELECT column_name FROM information_schema.columns "
                "WHERE table_name = 'inspection_details' AND column_name = 'suggested_part_id'"
            )
        ).fetchone()
        assert col_row is not None

        # Kiểm tra đủ >= 11 chỉ mục và Partial Unique Index IMEI
        pg_indexes = conn.execute(
            text(
                "SELECT indexname, indexdef FROM pg_indexes "
                "WHERE schemaname = 'public'"
            )
        ).fetchall()
        index_map = {name: definition for name, definition in pg_indexes}
        assert EXPECTED_INDEXES.issubset(index_map.keys())
        assert "WHERE" in index_map["uq_devices_active_imei1"].upper()
        assert "RETURNED_TO_SELLER" in index_map["uq_devices_active_imei1"]
        assert "SOLD" in index_map["uq_devices_active_imei1"]

        # Kiểm tra đủ 3 Trigger khóa bất biến trên bảng cha và 2 bảng con
        triggers = conn.execute(
            text(
                "SELECT tgname, tgrelid::regclass::text FROM pg_trigger "
                "WHERE NOT tgisinternal"
            )
        ).fetchall()
        assert dict(triggers) == EXPECTED_TRIGGERS

    # Kiểm tra downgrade base dọn sạch bảng & triggers, rồi upgrade head lại sạch
    command.downgrade(cfg, "base")
    assert inspect(temp_engine).get_table_names(schema="public") == ["alembic_version"]
    with temp_engine.connect() as conn:
        remaining_triggers = conn.execute(
            text("SELECT tgname FROM pg_trigger WHERE NOT tgisinternal")
        ).fetchall()
        assert remaining_triggers == []

    command.upgrade(cfg, "head")
    assert EXPECTED_CORE_TABLES.issubset(set(inspect(temp_engine).get_table_names(schema="public")))


def test_rdl_01_us_001_tc_02_alembic_schema_on_delete_restrict(
    isolated_pg_alembic_db: tuple[Engine, Config],
) -> None:
    """RDL-01-US-001-TC-02: Schema migrate từ Alembic từ chối DELETE vật lý ON DELETE RESTRICT."""
    temp_engine, cfg = isolated_pg_alembic_db
    command.upgrade(cfg, "head")
    _seed_locked_flow_sql(temp_engine)

    for delete_sql in (
        "DELETE FROM devices WHERE device_id = 'd-001'",
        "DELETE FROM spare_parts WHERE part_id = 'p-bat-14'",
    ):
        with pytest.raises(IntegrityError):
            with temp_engine.begin() as conn:
                conn.execute(text(delete_sql))


def test_rdl_01_us_001_tc_03_three_immutability_triggers_block_locked_mutations(
    isolated_pg_alembic_db: tuple[Engine, Config],
) -> None:
    """RDL-01-US-001-TC-03: 3 Trigger BR-04 chặn UPDATE/DELETE cả bảng cha lẫn 2 bảng con."""
    temp_engine, cfg = isolated_pg_alembic_db
    command.upgrade(cfg, "head")
    _seed_locked_flow_sql(temp_engine)

    # Khi is_locked = FALSE, các bảng vẫn cho phép cập nhật bình thường
    with temp_engine.begin() as conn:
        conn.execute(
            text(
                "UPDATE inspection_details SET note = 'Cap nhat truoc khoa' "
                "WHERE detail_id = 'det-001'"
            )
        )
        conn.execute(
            text(
                "UPDATE inspection_records SET is_locked = TRUE, locked_at = CURRENT_TIMESTAMP "
                "WHERE record_id = 'rec-001'"
            )
        )

    # Sau khi is_locked = TRUE, mọi UPDATE & DELETE trên cả 3 bảng đều bị trigger chặn
    blocked_statements = (
        "UPDATE inspection_records SET overall_score = 99 WHERE record_id = 'rec-001'",
        "DELETE FROM inspection_records WHERE record_id = 'rec-001'",
        "UPDATE inspection_details SET deducted_points = 0 WHERE detail_id = 'det-001'",
        "DELETE FROM inspection_details WHERE detail_id = 'det-001'",
        "UPDATE replacement_history SET quantity = 2 WHERE replacement_id = 'rep-001'",
        "DELETE FROM replacement_history WHERE replacement_id = 'rep-001'",
    )
    for stmt in blocked_statements:
        with pytest.raises((InternalError, ProgrammingError)) as exc_info:
            with temp_engine.begin() as conn:
                conn.execute(text(stmt))
        assert "BR-04" in str(exc_info.value)

    # Dữ liệu gốc vẫn nguyên vẹn sau các lần bị chặn
    with temp_engine.connect() as conn:
        score = conn.execute(
            text("SELECT overall_score FROM inspection_records WHERE record_id = 'rec-001'")
        ).scalar_one()
        points = conn.execute(
            text("SELECT deducted_points FROM inspection_details WHERE detail_id = 'det-001'")
        ).scalar_one()
        qty = conn.execute(
            text("SELECT quantity FROM replacement_history WHERE replacement_id = 'rep-001'")
        ).scalar_one()
        assert score == 92
        assert points == 8
        assert qty == 1
