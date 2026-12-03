from collections.abc import Generator
from uuid import uuid4

import pytest
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import case, create_engine, func, select, text
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session, sessionmaker

from alembic import command
from app.core.config import BACKEND_DIR, settings
from app.db import seed as seed_module
from app.db.seed import seed_base_data
from app.db.seed_inventory import (
    REQUIRED_AI_PART_CATEGORIES,
    SEED_EARLY_DEVICE_MODELS,
    SEED_PART_COMPATIBILITIES,
    SEED_SPARE_PARTS,
    seed_early_inventory_data,
)
from app.db.session import get_db
from app.main import create_app
from app.models import (
    DeviceModel,
    DeviceType,
    InspectionCriterion,
    PartCompatibility,
    SparePart,
    User,
)


@pytest.fixture
def temp_migrated_db() -> Generator[sessionmaker[Session]]:
    """Tạo PostgreSQL DB tạm đã migrate Alembic để test BE-017 idempotent & an toàn."""
    base_url = make_url(settings.DATABASE_URL)
    admin_url = base_url.set(database="postgres")
    temp_db_name = f"test_be017_{uuid4().hex[:12]}"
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


def test_be_017_specs_integrity_and_ai_categories() -> None:
    """BE-017: Đủ 5 model, 20 linh kiện, 6 nhóm AI và ràng buộc độ dài/giá/tồn kho."""
    assert len(SEED_EARLY_DEVICE_MODELS) == 5
    model_ids = {m.model_id for m in SEED_EARLY_DEVICE_MODELS}
    assert len(model_ids) == 5
    assert all(len(m.model_id) <= 36 and m.base_market_price > 0 for m in SEED_EARLY_DEVICE_MODELS)
    assert {m.device_type for m in SEED_EARLY_DEVICE_MODELS} == {
        DeviceType.SMARTPHONE,
        DeviceType.TABLET_SIM,
    }

    assert len(SEED_SPARE_PARTS) == 20
    part_ids = {p.part_id for p in SEED_SPARE_PARTS}
    part_codes = {p.part_code for p in SEED_SPARE_PARTS}
    assert len(part_ids) == 20
    assert len(part_codes) == 20
    assert "part-bat-ip14p-01" in part_ids
    assert all(len(p.part_id) <= 36 and len(p.part_code) <= 40 for p in SEED_SPARE_PARTS)
    assert all(p.unit_price > 0 for p in SEED_SPARE_PARTS)
    assert all(p.stock_quantity >= 0 and p.min_stock_threshold >= 0 for p in SEED_SPARE_PARTS)

    categories = {p.category for p in SEED_SPARE_PARTS}
    assert set(REQUIRED_AI_PART_CATEGORIES) <= categories

    # Có đủ linh kiện hết hàng (stock = 0) và dưới ngưỡng cảnh báo (stock <= threshold)
    assert any(p.stock_quantity == 0 for p in SEED_SPARE_PARTS)
    assert any(0 < p.stock_quantity <= p.min_stock_threshold for p in SEED_SPARE_PARTS)

    # Kiểm tra toàn vẹn cặp ánh xạ N-M linh kiện - dòng máy
    compat_pairs = [(c.part_code, c.model_id) for c in SEED_PART_COMPATIBILITIES]
    assert len(compat_pairs) == len(set(compat_pairs))
    assert all(part_code in part_codes for part_code, _ in compat_pairs)
    assert all(model_id in model_ids for _, model_id in compat_pairs)


def test_be_017_seed_early_inventory_is_idempotent_and_ready_for_ai_and_pricing(
    temp_migrated_db: sessionmaker[Session],
) -> None:
    """RDL-06-US-001-TC-01 (Seed): Idempotent 5 model, 20 linh kiện, tương thích N-M & tồn thấp."""
    with temp_migrated_db() as session:
        seed_base_data(session)
        first = seed_early_inventory_data(session)
        assert first.device_models_inserted == 2
        assert first.device_models_updated == 3
        assert first.spare_parts_inserted == 20
        assert first.spare_parts_updated == 0
        assert first.compatibilities_inserted == len(SEED_PART_COMPATIBILITIES)
        assert first.compatibilities_updated == 0

        # Chạy lần 2 phải idempotent hoàn toàn
        second = seed_early_inventory_data(session)
        assert second.device_models_inserted == 0
        assert second.device_models_updated == 5
        assert second.spare_parts_inserted == 0
        assert second.spare_parts_updated == 20
        assert second.compatibilities_inserted == 0
        assert second.compatibilities_updated == len(SEED_PART_COMPATIBILITIES)

        assert session.scalar(select(func.count()).select_from(DeviceModel)) == 5
        assert session.scalar(select(func.count()).select_from(SparePart)) == 20
        assert session.scalar(select(func.count()).select_from(PartCompatibility)) == len(
            SEED_PART_COMPATIBILITIES
        )

        # Mỗi dòng máy đều có >= 5 linh kiện tương thích và có IC_BO_MACH + PIN cho AI/Định giá
        for spec in SEED_EARLY_DEVICE_MODELS:
            compatible_parts = session.scalars(
                select(SparePart)
                .join(PartCompatibility, PartCompatibility.part_id == SparePart.part_id)
                .where(PartCompatibility.model_id == spec.model_id)
                .order_by(
                    case((SparePart.stock_quantity > 0, 1), else_=0).desc(),
                    SparePart.part_code.asc(),
                )
            ).all()
            assert len(compatible_parts) >= 5
            part_categories = {p.category for p in compatible_parts}
            assert "PIN" in part_categories
            assert "IC_BO_MACH" in part_categories

        # Xác minh quan hệ N-M: có linh kiện dùng chung cho nhiều dòng máy
        shared_pmic = session.scalars(
            select(PartCompatibility)
            .join(SparePart, SparePart.part_id == PartCompatibility.part_id)
            .where(SparePart.part_code == "IC-PMIC-338S-01")
        ).all()
        assert len({item.model_id for item in shared_pmic}) == 3

        # Cảnh báo tồn kho thấp & hết hàng (stock <= min_stock_threshold)
        low_stock_codes = set(
            session.scalars(
                select(SparePart.part_code).where(
                    SparePart.stock_quantity <= SparePart.min_stock_threshold
                )
            ).all()
        )
        assert low_stock_codes == {
            "BAT-IP15PM-01",
            "CAM-S23U-01",
            "IC-U2-HYDRA-01",
            "SCR-IP15PM-01",
            "IC-PMIC-PM8550-01",
        }


def test_be_017_seed_main_entrypoint_and_device_models_api(
    temp_migrated_db: sessionmaker[Session],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """BE-017: Entrypoint `make db-seed` (seed.main) nạp đủ nền + 5 model & 20 linh kiện."""
    monkeypatch.setattr(seed_module, "SessionLocal", temp_migrated_db)

    seed_module.main()
    seed_module.main()

    with temp_migrated_db() as check_session:
        assert check_session.scalar(select(func.count()).select_from(InspectionCriterion)) == 25
        assert check_session.scalar(select(func.count()).select_from(User)) == 3
        assert check_session.scalar(select(func.count()).select_from(DeviceModel)) == 5
        assert check_session.scalar(select(func.count()).select_from(SparePart)) == 20
        assert check_session.scalar(select(func.count()).select_from(PartCompatibility)) == len(
            SEED_PART_COMPATIBILITIES
        )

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
            login_res = client.post(
                "/api/v1/auth/login",
                json={"username": "admin", "password": "Admin@123", "client_platform": "WEB"},
            )
            assert login_res.status_code == 200
            token = login_res.json()["data"]["access_token"]

            models_res = client.get(
                "/api/v1/device-models",
                headers={"Authorization": f"Bearer {token}"},
            )
            assert models_res.status_code == 200
            data = models_res.json()["data"]
            assert data["total"] == 5
            assert all(float(item["base_market_price"]) > 0 for item in data["items"])
    finally:
        app.dependency_overrides.clear()
