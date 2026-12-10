"""Kiểm thử hợp đồng tối ưu tải, chỉ mục PostgreSQL và Locust (BE-036 / RDL-10-US-003-TC-01).

Xác minh:
1. Cấu hình Connection Pool SQLAlchemy phù hợp tải >= 50 người dùng đồng thời.
2. Kịch bản Locust `backend/scripts/locustfile.py` hợp lệ, bao phủ đủ 4 nhóm tác nhân
   (Public QR, Salesperson, Technician, Admin) và cưỡng chế ngưỡng NFR-01 (`p95 < 200ms`).
3. Trên PostgreSQL thật đã nạp dữ liệu mẫu PI 4.2 (`>= 100` máy, `>= 200` phiếu, `>= 50` LK):
   - Tồn tại đủ 11 chỉ mục tối ưu Bảng 3.6 + 3 Triggers `BR-04` trong `pg_indexes`/`pg_trigger`.
   - 6 truy vấn cốt lõi chạy `EXPLAIN (ANALYZE, BUFFERS)` đạt thời gian thực thi `< 50 ms`
     và ưu tiên Index Scan khi tối ưu hóa bộ lập kế hoạch.
"""

from __future__ import annotations

import json
import subprocess
import sys
from collections.abc import Generator
from pathlib import Path
from uuid import uuid4

import pytest
from alembic.config import Config
from sqlalchemy import create_engine, select, text
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session, sessionmaker

from alembic import command
from app.core.config import BACKEND_DIR, Settings, settings
from app.db.session import engine as app_engine
from app.models import Device

_SCRIPTS_DIR = BACKEND_DIR / "scripts"
if str(_SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(_SCRIPTS_DIR))

from seed_sample_data import seed_full_sample_data  # noqa: E402

REQUIRED_TABLE_3_6_INDEXES = frozenset(
    {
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
        "devices_qr_code_key",
    }
)

REQUIRED_BR04_TRIGGERS = frozenset(
    {
        "trg_lock_inspection_records",
        "trg_lock_inspection_details",
        "trg_lock_replacement_history",
    }
)


def _inspect_locustfile_in_subprocess() -> dict[str, object]:
    """Import locustfile trong tiến trình con để tránh gevent.monkey.patch_all() trong pytest."""
    path = BACKEND_DIR / "scripts" / "locustfile.py"
    assert path.is_file(), f"Không tìm thấy {path}"
    probe = (
        "import importlib.util, json, sys; "
        f"spec = importlib.util.spec_from_file_location('be036_locust', r'{path}'); "
        "mod = importlib.util.module_from_spec(spec); "
        "sys.modules['be036_locust'] = mod; "
        "spec.loader.exec_module(mod); "
        "classes = [mod.PublicQrCustomerUser, mod.SalespersonWebUser, "
        "mod.TechnicianAndroidUser, mod.AdminDashboardUser]; "
        "print(json.dumps({"
        "'p95': mod.NFR01_P95_THRESHOLD_MS, "
        "'max_fail': mod.NFR01_MAX_FAIL_RATIO, "
        "'total_weight': sum(c.weight for c in classes), "
        "'task_counts': {c.__name__: len(c.tasks) for c in classes}"
        "}))"
    )
    proc = subprocess.run(
        [sys.executable, "-c", probe],
        capture_output=True,
        text=True,
        check=True,
    )
    return json.loads(proc.stdout.strip().splitlines()[-1])


@pytest.fixture(scope="module")
def be036_pi42_engine() -> Generator[tuple[sessionmaker[Session], str]]:
    """Tạo DB tạm đã migrate 0002 + nạp PI 4.2 + ANALYZE để kiểm chứng pg_indexes & EXPLAIN."""
    base_url = make_url(settings.DATABASE_URL)
    admin_url = base_url.set(database="postgres")
    temp_db_name = f"test_be036_idx_{uuid4().hex[:10]}"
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
        seed_full_sample_data(seed_session)

    with temp_engine.connect().execution_options(isolation_level="AUTOCOMMIT") as conn:
        conn.execute(text("ANALYZE;"))

    try:
        yield session_factory, temp_url
    finally:
        temp_engine.dispose()
        with admin_engine.connect() as conn:
            conn.execute(text(f'DROP DATABASE IF EXISTS "{temp_db_name}" WITH (FORCE)'))
        admin_engine.dispose()


def test_be_036_db_connection_pool_and_locustfile_contract() -> None:
    """BE-036: Xác minh Connection Pool SQLAlchemy (>=20+20) & hợp đồng kịch bản Locust NFR-01."""
    default_cfg = Settings()
    assert default_cfg.DB_POOL_SIZE >= 20
    assert default_cfg.DB_MAX_OVERFLOW >= 20
    assert default_cfg.DB_POOL_TIMEOUT >= 15
    assert default_cfg.DB_POOL_RECYCLE >= 300
    assert app_engine.pool.size() >= 20

    locust_info = _inspect_locustfile_in_subprocess()
    assert float(locust_info["p95"]) <= 200.0
    assert float(locust_info["max_fail"]) == 0.0
    assert int(locust_info["total_weight"]) == 10
    task_counts = locust_info["task_counts"]
    assert isinstance(task_counts, dict) and len(task_counts) == 4
    for cls_name, cnt in task_counts.items():
        assert int(cnt) >= 2, f"{cls_name} cần có tối thiểu 2 tác vụ tải"

    req_dev = Path(BACKEND_DIR / "requirements-dev.txt").read_text(encoding="utf-8")
    assert "locust==" in req_dev


def test_rdl_10_us_003_tc_01_pg_indexes_triggers_and_explain_analyze_fast(
    be036_pi42_engine: tuple[sessionmaker[Session], str],
) -> None:
    """RDL-10-US-003-TC-01 (BE-036): Đủ 12+ chỉ mục Bảng 3.6, 3 Triggers BR-04 & EXPLAIN < 50ms."""
    session_factory, _temp_url = be036_pi42_engine

    with session_factory() as db:
        index_names = set(
            db.execute(
                text("SELECT indexname FROM pg_indexes WHERE schemaname = 'public'")
            ).scalars()
        )
        missing_indexes = REQUIRED_TABLE_3_6_INDEXES - index_names
        assert not missing_indexes, f"Thiếu chỉ mục Bảng 3.6 trong pg_indexes: {missing_indexes}"

        trigger_names = set(
            db.execute(text("SELECT tgname FROM pg_trigger WHERE NOT tgisinternal")).scalars()
        )
        missing_triggers = REQUIRED_BR04_TRIGGERS - trigger_names
        assert not missing_triggers, f"Thiếu Trigger BR-04: {missing_triggers}"

        sample_device = db.scalar(select(Device).where(Device.qr_code.is_not(None)).limit(1))
        assert sample_device is not None and sample_device.qr_code is not None

        # Kiểm chứng 6 truy vấn nóng có Execution Time < 50ms & dùng Index (enable_seqscan=off)
        queries = [
            (
                "devices_qr_code_key",
                "SELECT device_id, status FROM devices WHERE qr_code = :qr_code",
                {"qr_code": sample_device.qr_code},
            ),
            (
                "idx_devices_imei1",
                "SELECT device_id, receipt_code FROM devices WHERE imei_1 = :imei",
                {"imei": sample_device.imei_1},
            ),
            (
                "idx_devices_status_created",
                (
                    "SELECT device_id, receipt_code FROM devices "
                    "WHERE status = 'READY_FOR_SALE' ORDER BY created_at DESC LIMIT 20"
                ),
                {},
            ),
            (
                "idx_inspections_device_locked",
                (
                    "SELECT record_id, overall_score FROM inspection_records "
                    "WHERE device_id = :dev_id AND is_locked = TRUE "
                    "ORDER BY created_at DESC LIMIT 1"
                ),
                {"dev_id": sample_device.device_id},
            ),
            (
                "idx_part_compat_model",
                (
                    "SELECT sp.part_id, sp.part_code FROM part_compatibilities pc "
                    "JOIN spare_parts sp ON sp.part_id = pc.part_id "
                    "WHERE pc.model_id = :model_id"
                ),
                {"model_id": sample_device.model_id},
            ),
            (
                "idx_spare_parts_low_stock",
                (
                    "SELECT part_id, part_code, stock_quantity FROM spare_parts "
                    "WHERE stock_quantity <= min_stock_threshold ORDER BY stock_quantity ASC"
                ),
                {},
            ),
        ]

        # Tắt seqscan trong phiên kiểm chứng kế hoạch để xác nhận index thực sự hợp lệ với truy vấn
        db.execute(text("SET LOCAL enable_seqscan = off"))
        for expected_index, sql, params in queries:
            plan_json = db.execute(
                text(f"EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON) {sql}"),
                params,
            ).scalar_one()
            plan_str = str(plan_json)
            exec_ms = float(plan_json[0]["Execution Time"])
            assert expected_index in plan_str, (
                f"Truy vấn không sử dụng chỉ mục {expected_index}: {plan_str}"
            )
            assert exec_ms < 50.0, f"Execution Time quá chậm ({exec_ms}ms) cho {expected_index}"
