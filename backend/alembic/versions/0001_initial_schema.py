"""initial_schema: 14 bang, Partial Unique Indexes va 3 Trigger bat bien BR-04.

Revision ID: 0001
Revises:
Create Date: 2026-12-01 17:32:54.038915

"""

from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "0001"
down_revision: str | Sequence[str] | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_TRIGGER_SQL_PARENT_FN = (
    "CREATE OR REPLACE FUNCTION prevent_locked_inspection_modification()\n"
    "RETURNS TRIGGER AS $$\n"
    "BEGIN\n"
    "    IF OLD.is_locked = TRUE THEN\n"
    "        RAISE EXCEPTION 'Phieu kiem dinh % da duoc khoa bat bien (BR-04), "
    "khong the chinh sua hoac xoa.', OLD.record_id;\n"
    "    END IF;\n"
    "    RETURN COALESCE(NEW, OLD);\n"
    "END;\n"
    "$$ LANGUAGE plpgsql;"
)

_TRIGGER_SQL_CHILD_FN = (
    "CREATE OR REPLACE FUNCTION prevent_locked_child_modification()\n"
    "RETURNS TRIGGER AS $$\n"
    "DECLARE\n"
    "    v_locked BOOLEAN;\n"
    "BEGIN\n"
    "    SELECT is_locked INTO v_locked\n"
    "    FROM inspection_records\n"
    "    WHERE record_id = OLD.record_id;\n"
    "\n"
    "    IF v_locked IS TRUE THEN\n"
    "        RAISE EXCEPTION 'Phieu kiem dinh % da duoc khoa bat bien (BR-04), "
    "khong the chinh sua hoac xoa du lieu con.', OLD.record_id;\n"
    "    END IF;\n"
    "    RETURN COALESCE(NEW, OLD);\n"
    "END;\n"
    "$$ LANGUAGE plpgsql;"
)


def _create_immutability_triggers() -> None:
    """Tạo 2 hàm & 3 Trigger khóa bất biến BR-04 trên bảng cha và 2 bảng con."""
    op.execute(_TRIGGER_SQL_PARENT_FN)
    op.execute(
        "CREATE TRIGGER trg_lock_inspection_records "
        "BEFORE UPDATE OR DELETE ON inspection_records "
        "FOR EACH ROW EXECUTE FUNCTION prevent_locked_inspection_modification();"
    )
    op.execute(_TRIGGER_SQL_CHILD_FN)
    op.execute(
        "CREATE TRIGGER trg_lock_inspection_details "
        "BEFORE UPDATE OR DELETE ON inspection_details "
        "FOR EACH ROW EXECUTE FUNCTION prevent_locked_child_modification();"
    )
    op.execute(
        "CREATE TRIGGER trg_lock_replacement_history "
        "BEFORE UPDATE OR DELETE ON replacement_history "
        "FOR EACH ROW EXECUTE FUNCTION prevent_locked_child_modification();"
    )


def _drop_immutability_triggers() -> None:
    """Gỡ bỏ 3 Trigger và 2 hàm khóa bất biến theo đúng thứ tự phụ thuộc."""
    op.execute(
        "DROP TRIGGER IF EXISTS trg_lock_replacement_history ON replacement_history;"
    )
    op.execute(
        "DROP TRIGGER IF EXISTS trg_lock_inspection_details ON inspection_details;"
    )
    op.execute(
        "DROP TRIGGER IF EXISTS trg_lock_inspection_records ON inspection_records;"
    )
    op.execute("DROP FUNCTION IF EXISTS prevent_locked_child_modification();")
    op.execute("DROP FUNCTION IF EXISTS prevent_locked_inspection_modification();")


def upgrade() -> None:
    """Upgrade schema."""
    op.create_table(
        "customers",
        sa.Column("customer_id", sa.String(length=36), nullable=False),
        sa.Column("full_name", sa.String(length=100), nullable=False),
        sa.Column("phone_number", sa.String(length=15), nullable=False),
        sa.Column("cccd_number", sa.String(length=20), nullable=True),
        sa.Column("customer_type", sa.String(length=20), nullable=False),
        sa.Column("address", sa.Text(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "customer_type IN ('SELLER', 'BUYER', 'BOTH')",
            name="ck_customers_customer_type",
        ),
        sa.PrimaryKeyConstraint("customer_id"),
    )
    op.create_table(
        "device_models",
        sa.Column("model_id", sa.String(length=36), nullable=False),
        sa.Column("device_type", sa.String(length=20), nullable=False),
        sa.Column("brand", sa.String(length=50), nullable=False),
        sa.Column("model_name", sa.String(length=100), nullable=False),
        sa.Column("storage_capacity", sa.String(length=20), nullable=False),
        sa.Column(
            "base_market_price",
            sa.Numeric(precision=12, scale=2),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "device_type IN ('SMARTPHONE', 'TABLET_SIM')",
            name="ck_device_models_device_type",
        ),
        sa.CheckConstraint(
            "base_market_price >= 0",
            name="ck_device_models_base_market_price",
        ),
        sa.PrimaryKeyConstraint("model_id"),
        sa.UniqueConstraint(
            "brand",
            "model_name",
            "storage_capacity",
            name="uq_device_models_brand_name_storage",
        ),
    )
    op.create_table(
        "inspection_criteria",
        sa.Column("criteria_id", sa.String(length=10), nullable=False),
        sa.Column("group_name", sa.String(length=50), nullable=False),
        sa.Column("criteria_name", sa.String(length=120), nullable=False),
        sa.Column("pass_standard", sa.Text(), nullable=False),
        sa.Column("min_deduction", sa.Integer(), nullable=False),
        sa.Column("max_deduction", sa.Integer(), nullable=False),
        sa.Column(
            "is_critical",
            sa.Boolean(),
            server_default=sa.text("false"),
            nullable=False,
        ),
        sa.Column("display_order", sa.Integer(), nullable=False),
        sa.CheckConstraint(
            "max_deduction >= min_deduction",
            name="ck_inspection_criteria_max_deduction",
        ),
        sa.CheckConstraint(
            "min_deduction >= 0",
            name="ck_inspection_criteria_min_deduction",
        ),
        sa.PrimaryKeyConstraint("criteria_id"),
    )
    op.create_table(
        "spare_parts",
        sa.Column("part_id", sa.String(length=36), nullable=False),
        sa.Column("part_code", sa.String(length=40), nullable=False),
        sa.Column("part_name", sa.String(length=150), nullable=False),
        sa.Column("category", sa.String(length=50), nullable=False),
        sa.Column("unit_price", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column(
            "stock_quantity",
            sa.Integer(),
            server_default=sa.text("0"),
            nullable=False,
        ),
        sa.Column(
            "min_stock_threshold",
            sa.Integer(),
            server_default=sa.text("5"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "min_stock_threshold >= 0",
            name="ck_spare_parts_min_stock_threshold",
        ),
        sa.CheckConstraint(
            "stock_quantity >= 0",
            name="ck_spare_parts_stock_quantity",
        ),
        sa.CheckConstraint(
            "unit_price >= 0",
            name="ck_spare_parts_unit_price",
        ),
        sa.PrimaryKeyConstraint("part_id"),
        sa.UniqueConstraint("part_code"),
    )
    op.create_index(
        "idx_spare_parts_low_stock",
        "spare_parts",
        ["stock_quantity"],
        unique=False,
        postgresql_where=sa.text("stock_quantity <= min_stock_threshold"),
    )
    op.create_table(
        "users",
        sa.Column("user_id", sa.String(length=36), nullable=False),
        sa.Column("username", sa.String(length=50), nullable=False),
        sa.Column("password_hash", sa.String(length=255), nullable=False),
        sa.Column("full_name", sa.String(length=100), nullable=False),
        sa.Column("role", sa.String(length=20), nullable=False),
        sa.Column(
            "is_active",
            sa.Boolean(),
            server_default=sa.text("true"),
            nullable=False,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "role IN ('ADMIN', 'TECHNICIAN', 'SALESPERSON')",
            name="ck_users_role",
        ),
        sa.PrimaryKeyConstraint("user_id"),
        sa.UniqueConstraint("username"),
    )
    op.create_table(
        "audit_logs",
        sa.Column("log_id", sa.String(length=36), nullable=False),
        sa.Column("actor_id", sa.String(length=36), nullable=False),
        sa.Column("action", sa.String(length=50), nullable=False),
        sa.Column("entity_name", sa.String(length=50), nullable=False),
        sa.Column("entity_id", sa.String(length=36), nullable=False),
        sa.Column(
            "payload_json",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=True,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["actor_id"], ["users.user_id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("log_id"),
    )
    op.create_table(
        "devices",
        sa.Column("device_id", sa.String(length=36), nullable=False),
        sa.Column("receipt_code", sa.String(length=30), nullable=False),
        sa.Column("model_id", sa.String(length=36), nullable=False),
        sa.Column("seller_id", sa.String(length=36), nullable=False),
        sa.Column("received_by", sa.String(length=36), nullable=False),
        sa.Column("imei_1", sa.String(length=15), nullable=False),
        sa.Column("imei_2", sa.String(length=15), nullable=True),
        sa.Column("serial_number", sa.String(length=50), nullable=True),
        sa.Column("color", sa.String(length=30), nullable=True),
        sa.Column("accessories_note", sa.Text(), nullable=True),
        sa.Column("initial_condition_note", sa.Text(), nullable=True),
        sa.Column("qr_code", sa.String(length=64), nullable=True),
        sa.Column(
            "specs_json",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=True,
        ),
        sa.Column(
            "status",
            sa.String(length=30),
            server_default=sa.text("'PENDING_INSPECTION'"),
            nullable=False,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.CheckConstraint("imei_1 ~ '^[0-9]{15}$'", name="ck_devices_imei_1"),
        sa.CheckConstraint(
            "imei_2 IS NULL OR imei_2 ~ '^[0-9]{15}$'",
            name="ck_devices_imei_2",
        ),
        sa.CheckConstraint(
            "status IN ('PENDING_INSPECTION', 'INSPECTING', 'RETURNED_TO_SELLER', "
            "'WAITING_APPROVAL', 'REFURBISHING', 'LOCKED', 'READY_FOR_SALE', "
            "'SOLD', 'IN_WARRANTY')",
            name="ck_devices_status",
        ),
        sa.ForeignKeyConstraint(
            ["model_id"],
            ["device_models.model_id"],
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["received_by"],
            ["users.user_id"],
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["seller_id"],
            ["customers.customer_id"],
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("device_id"),
        sa.UniqueConstraint("qr_code"),
        sa.UniqueConstraint("receipt_code"),
    )
    op.create_index("idx_devices_imei1", "devices", ["imei_1"], unique=False)
    op.create_index("idx_devices_imei2", "devices", ["imei_2"], unique=False)
    op.create_index("idx_devices_serial", "devices", ["serial_number"], unique=False)
    op.create_index(
        "idx_devices_status_created",
        "devices",
        ["status", sa.literal_column("created_at DESC")],
        unique=False,
    )
    op.create_index(
        "uq_devices_active_imei1",
        "devices",
        ["imei_1"],
        unique=True,
        postgresql_where=sa.text("status NOT IN ('RETURNED_TO_SELLER', 'SOLD')"),
    )
    op.create_index(
        "uq_devices_active_imei2",
        "devices",
        ["imei_2"],
        unique=True,
        postgresql_where=sa.text(
            "imei_2 IS NOT NULL AND status NOT IN ('RETURNED_TO_SELLER', 'SOLD')"
        ),
    )
    op.create_table(
        "part_compatibilities",
        sa.Column("compatibility_id", sa.String(length=36), nullable=False),
        sa.Column("part_id", sa.String(length=36), nullable=False),
        sa.Column("model_id", sa.String(length=36), nullable=False),
        sa.Column("technical_note", sa.Text(), nullable=True),
        sa.ForeignKeyConstraint(
            ["model_id"],
            ["device_models.model_id"],
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["part_id"],
            ["spare_parts.part_id"],
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("compatibility_id"),
        sa.UniqueConstraint(
            "part_id",
            "model_id",
            name="uq_part_compatibilities_part_model",
        ),
    )
    op.create_index(
        "idx_part_compat_model",
        "part_compatibilities",
        ["model_id", "part_id"],
        unique=False,
    )
    op.create_table(
        "device_images",
        sa.Column("image_id", sa.String(length=36), nullable=False),
        sa.Column("device_id", sa.String(length=36), nullable=False),
        sa.Column("image_type", sa.String(length=30), nullable=False),
        sa.Column("image_url", sa.Text(), nullable=False),
        sa.Column("uploaded_by", sa.String(length=36), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "image_type IN ('FRONT', 'BACK', 'LEFT_EDGE', 'RIGHT_EDGE', "
            "'INSPECTION_DEFECT', 'WARRANTY_INTAKE')",
            name="ck_device_images_image_type",
        ),
        sa.ForeignKeyConstraint(
            ["device_id"],
            ["devices.device_id"],
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["uploaded_by"],
            ["users.user_id"],
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("image_id"),
    )
    op.create_table(
        "inspection_records",
        sa.Column("record_id", sa.String(length=36), nullable=False),
        sa.Column("device_id", sa.String(length=36), nullable=False),
        sa.Column("technician_id", sa.String(length=36), nullable=False),
        sa.Column("approved_by", sa.String(length=36), nullable=True),
        sa.Column("overall_score", sa.Integer(), nullable=False),
        sa.Column("overall_grade", sa.String(length=15), nullable=False),
        sa.Column(
            "total_replacement_cost",
            sa.Numeric(precision=12, scale=2),
            server_default=sa.text("0"),
            nullable=False,
        ),
        sa.Column("suggested_price", sa.Numeric(precision=12, scale=2), nullable=True),
        sa.Column(
            "final_retail_price",
            sa.Numeric(precision=12, scale=2),
            nullable=True,
        ),
        sa.Column("seller_agreed", sa.Boolean(), nullable=True),
        sa.Column(
            "is_locked",
            sa.Boolean(),
            server_default=sa.text("false"),
            nullable=False,
        ),
        sa.Column("locked_at", sa.DateTime(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "overall_grade IN ('A', 'B', 'C', 'REJECTED')",
            name="ck_inspection_records_overall_grade",
        ),
        sa.CheckConstraint(
            "final_retail_price >= 0",
            name="ck_inspection_records_final_retail_price",
        ),
        sa.CheckConstraint(
            "overall_score BETWEEN 0 AND 100",
            name="ck_inspection_records_overall_score",
        ),
        sa.CheckConstraint(
            "suggested_price >= 0",
            name="ck_inspection_records_suggested_price",
        ),
        sa.CheckConstraint(
            "total_replacement_cost >= 0",
            name="ck_inspection_records_total_replacement_cost",
        ),
        sa.ForeignKeyConstraint(["approved_by"], ["users.user_id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["device_id"], ["devices.device_id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(
            ["technician_id"],
            ["users.user_id"],
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("record_id"),
    )
    op.create_index(
        "idx_inspections_device_locked",
        "inspection_records",
        ["device_id", "is_locked", sa.literal_column("created_at DESC")],
        unique=False,
    )
    op.create_table(
        "sales_invoices",
        sa.Column("invoice_id", sa.String(length=36), nullable=False),
        sa.Column("invoice_code", sa.String(length=30), nullable=False),
        sa.Column("device_id", sa.String(length=36), nullable=False),
        sa.Column("buyer_id", sa.String(length=36), nullable=False),
        sa.Column("salesperson_id", sa.String(length=36), nullable=False),
        sa.Column("sale_price", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column("payment_method", sa.String(length=30), nullable=False),
        sa.Column("warranty_months", sa.Integer(), nullable=False),
        sa.Column("warranty_start_date", sa.Date(), nullable=False),
        sa.Column("warranty_end_date", sa.Date(), nullable=False),
        sa.Column(
            "sold_at",
            sa.DateTime(),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "payment_method IN ('CASH', 'BANK_TRANSFER', 'CARD')",
            name="ck_sales_invoices_payment_method",
        ),
        sa.CheckConstraint("sale_price >= 0", name="ck_sales_invoices_sale_price"),
        sa.CheckConstraint(
            "warranty_end_date >= warranty_start_date",
            name="ck_sales_invoices_warranty_dates",
        ),
        sa.CheckConstraint(
            "warranty_months IN (3, 6, 12)",
            name="ck_sales_invoices_warranty_months",
        ),
        sa.ForeignKeyConstraint(
            ["buyer_id"],
            ["customers.customer_id"],
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(["device_id"], ["devices.device_id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(
            ["salesperson_id"],
            ["users.user_id"],
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("invoice_id"),
        sa.UniqueConstraint("device_id"),
        sa.UniqueConstraint("invoice_code"),
    )
    op.create_table(
        "inspection_details",
        sa.Column("detail_id", sa.String(length=36), nullable=False),
        sa.Column("record_id", sa.String(length=36), nullable=False),
        sa.Column("criteria_id", sa.String(length=10), nullable=False),
        sa.Column("result_status", sa.String(length=20), nullable=False),
        sa.Column(
            "deducted_points",
            sa.Integer(),
            server_default=sa.text("0"),
            nullable=False,
        ),
        sa.Column("suggested_part_id", sa.String(length=36), nullable=True),
        sa.Column("note", sa.Text(), nullable=True),
        sa.Column("evidence_image_url", sa.Text(), nullable=True),
        sa.CheckConstraint(
            "result_status IN ('PASS', 'DEGRADED', 'FAIL_REPLACE')",
            name="ck_inspection_details_result_status",
        ),
        sa.CheckConstraint(
            "deducted_points >= 0",
            name="ck_inspection_details_deducted_points",
        ),
        sa.ForeignKeyConstraint(
            ["criteria_id"],
            ["inspection_criteria.criteria_id"],
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["record_id"],
            ["inspection_records.record_id"],
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["suggested_part_id"],
            ["spare_parts.part_id"],
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("detail_id"),
        sa.UniqueConstraint(
            "record_id",
            "criteria_id",
            name="uq_inspection_details_record_criteria",
        ),
    )
    op.create_table(
        "replacement_history",
        sa.Column("replacement_id", sa.String(length=36), nullable=False),
        sa.Column("device_id", sa.String(length=36), nullable=False),
        sa.Column("record_id", sa.String(length=36), nullable=False),
        sa.Column("part_id", sa.String(length=36), nullable=False),
        sa.Column("criteria_id", sa.String(length=10), nullable=True),
        sa.Column(
            "quantity",
            sa.Integer(),
            server_default=sa.text("1"),
            nullable=False,
        ),
        sa.Column(
            "unit_cost_snapshot",
            sa.Numeric(precision=12, scale=2),
            nullable=False,
        ),
        sa.Column("approved_by", sa.String(length=36), nullable=False),
        sa.Column("replaced_by", sa.String(length=36), nullable=True),
        sa.Column(
            "replaced_at",
            sa.DateTime(),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.CheckConstraint("quantity > 0", name="ck_replacement_history_quantity"),
        sa.CheckConstraint(
            "unit_cost_snapshot >= 0",
            name="ck_replacement_history_unit_cost_snapshot",
        ),
        sa.ForeignKeyConstraint(["approved_by"], ["users.user_id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(
            ["criteria_id"],
            ["inspection_criteria.criteria_id"],
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(["device_id"], ["devices.device_id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["part_id"], ["spare_parts.part_id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(
            ["record_id"],
            ["inspection_records.record_id"],
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(["replaced_by"], ["users.user_id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("replacement_id"),
    )
    op.create_index(
        "idx_replacement_device",
        "replacement_history",
        ["device_id", sa.literal_column("replaced_at DESC")],
        unique=False,
    )
    op.create_table(
        "warranty_tickets",
        sa.Column("ticket_id", sa.String(length=36), nullable=False),
        sa.Column("ticket_code", sa.String(length=30), nullable=False),
        sa.Column("device_id", sa.String(length=36), nullable=False),
        sa.Column("invoice_id", sa.String(length=36), nullable=False),
        sa.Column("received_by", sa.String(length=36), nullable=False),
        sa.Column("technician_id", sa.String(length=36), nullable=True),
        sa.Column("issue_description", sa.Text(), nullable=False),
        sa.Column("intake_image_url", sa.Text(), nullable=True),
        sa.Column(
            "ticket_status",
            sa.String(length=20),
            server_default=sa.text("'RECEIVED'"),
            nullable=False,
        ),
        sa.Column("resolution_note", sa.Text(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.Column("closed_at", sa.DateTime(), nullable=True),
        sa.CheckConstraint(
            "ticket_status IN ('RECEIVED', 'DIAGNOSING', 'REPAIRING', "
            "'COMPLETED', 'REJECTED')",
            name="ck_warranty_tickets_ticket_status",
        ),
        sa.ForeignKeyConstraint(["device_id"], ["devices.device_id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(
            ["invoice_id"],
            ["sales_invoices.invoice_id"],
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(["received_by"], ["users.user_id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(
            ["technician_id"],
            ["users.user_id"],
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("ticket_id"),
        sa.UniqueConstraint("ticket_code"),
    )
    op.create_index(
        "idx_warranty_open_unique",
        "warranty_tickets",
        ["device_id"],
        unique=True,
        postgresql_where=sa.text("ticket_status IN ('RECEIVED', 'DIAGNOSING', 'REPAIRING')"),
    )
    _create_immutability_triggers()


def downgrade() -> None:
    """Downgrade schema."""
    _drop_immutability_triggers()
    op.drop_index(
        "idx_warranty_open_unique",
        table_name="warranty_tickets",
        postgresql_where=sa.text("ticket_status IN ('RECEIVED', 'DIAGNOSING', 'REPAIRING')"),
    )
    op.drop_table("warranty_tickets")
    op.drop_index("idx_replacement_device", table_name="replacement_history")
    op.drop_table("replacement_history")
    op.drop_table("inspection_details")
    op.drop_table("sales_invoices")
    op.drop_index("idx_inspections_device_locked", table_name="inspection_records")
    op.drop_table("inspection_records")
    op.drop_table("device_images")
    op.drop_index("idx_part_compat_model", table_name="part_compatibilities")
    op.drop_table("part_compatibilities")
    op.drop_index(
        "uq_devices_active_imei2",
        table_name="devices",
        postgresql_where=sa.text(
            "imei_2 IS NOT NULL AND status NOT IN ('RETURNED_TO_SELLER', 'SOLD')"
        ),
    )
    op.drop_index(
        "uq_devices_active_imei1",
        table_name="devices",
        postgresql_where=sa.text("status NOT IN ('RETURNED_TO_SELLER', 'SOLD')"),
    )
    op.drop_index("idx_devices_status_created", table_name="devices")
    op.drop_index("idx_devices_serial", table_name="devices")
    op.drop_index("idx_devices_imei2", table_name="devices")
    op.drop_index("idx_devices_imei1", table_name="devices")
    op.drop_table("devices")
    op.drop_table("audit_logs")
    op.drop_table("users")
    op.drop_index(
        "idx_spare_parts_low_stock",
        table_name="spare_parts",
        postgresql_where=sa.text("stock_quantity <= min_stock_threshold"),
    )
    op.drop_table("spare_parts")
    op.drop_table("inspection_criteria")
    op.drop_table("device_models")
    op.drop_table("customers")
