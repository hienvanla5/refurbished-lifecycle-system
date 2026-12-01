from collections.abc import Generator
from uuid import uuid4

import pytest
from alembic.config import Config
from sqlalchemy import create_engine, func, select, text
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session

from alembic import command
from app.core.config import BACKEND_DIR, settings
from app.core.security import hash_password, verify_password
from app.db.seed import (
    DEFAULT_CHECKLIST_PATH,
    SEED_DEVICE_MODELS,
    SEED_USERS,
    load_bm02_criteria,
    seed_base_data,
)
from app.models import DeviceModel, DeviceType, InspectionCriterion, User, UserRole


@pytest.fixture
def migrated_temp_session() -> Generator[Session]:
    """Tạo DB PostgreSQL tạm đã migrate Alembic để kiểm thử seed idempotent."""
    base_url = make_url(settings.DATABASE_URL)
    admin_url = base_url.set(database="postgres")
    temp_db_name = f"test_be010_{uuid4().hex[:12]}"
    temp_url = base_url.set(database=temp_db_name).render_as_string(hide_password=False)

    admin_engine = create_engine(admin_url, isolation_level="AUTOCOMMIT", future=True)
    with admin_engine.connect() as conn:
        conn.execute(text(f'CREATE DATABASE "{temp_db_name}"'))

    temp_engine = create_engine(temp_url, future=True)
    cfg = Config(str(BACKEND_DIR / "alembic.ini"))
    cfg.set_main_option("script_location", str(BACKEND_DIR / "alembic"))
    cfg.set_main_option("sqlalchemy.url", temp_url)
    command.upgrade(cfg, "head")

    session = Session(bind=temp_engine)
    try:
        yield session
    finally:
        session.close()
        temp_engine.dispose()
        with admin_engine.connect() as conn:
            conn.execute(text(f'DROP DATABASE IF EXISTS "{temp_db_name}" WITH (FORCE)'))
        admin_engine.dispose()


def test_be_010_password_hashing_and_bm02_loader() -> None:
    """BE-010: Tiện ích băm bcrypt và nạp đúng 25 tiêu chí từ 05-checklist-bm02.json."""
    hashed = hash_password("Admin@123")
    assert hashed != "Admin@123"
    assert hashed.startswith("$2")
    assert verify_password("Admin@123", hashed) is True
    assert verify_password("WrongPassword", hashed) is False
    assert verify_password("", hashed) is False
    assert verify_password("Admin@123", "not-a-valid-hash") is False

    with pytest.raises(ValueError):
        hash_password("")
    with pytest.raises(ValueError):
        hash_password("a" * 73)

    criteria = load_bm02_criteria(DEFAULT_CHECKLIST_PATH)
    assert len(criteria) == 25
    assert [c["criteria_id"] for c in criteria] == [f"CK{i:02d}" for i in range(1, 26)]


def test_be_010_seed_base_data_is_idempotent_and_complete(
    migrated_temp_session: Session,
) -> None:
    """BE-010: Seed 25 tiêu chí (CK25 critical), 3 users và 3 device_models idempotent."""
    first = seed_base_data(migrated_temp_session)
    assert first.criteria_inserted == 25
    assert first.criteria_updated == 0
    assert first.users_inserted == 3
    assert first.users_updated == 0
    assert first.device_models_inserted == 3
    assert first.device_models_updated == 0

    # Chạy lần 2 không tạo trùng và cập nhật idempotent toàn bộ bản ghi
    second = seed_base_data(migrated_temp_session)
    assert second.criteria_inserted == 0
    assert second.criteria_updated == 25
    assert second.users_inserted == 0
    assert second.users_updated == 3
    assert second.device_models_inserted == 0
    assert second.device_models_updated == 3

    assert migrated_temp_session.scalar(select(func.count()).select_from(InspectionCriterion)) == 25
    assert migrated_temp_session.scalar(select(func.count()).select_from(User)) == 3
    assert migrated_temp_session.scalar(select(func.count()).select_from(DeviceModel)) == 3

    # Kiểm tra CK25 is_critical = True và đúng thứ tự display_order 1..25
    criteria = migrated_temp_session.scalars(
        select(InspectionCriterion).order_by(InspectionCriterion.display_order)
    ).all()
    assert [c.display_order for c in criteria] == list(range(1, 26))
    critical_ids = [c.criteria_id for c in criteria if c.is_critical]
    assert critical_ids == ["CK25"]

    # Kiểm tra 3 tài khoản theo 3 vai trò và mật khẩu đã băm bcrypt
    users_by_name = {
        user.username: user
        for user in migrated_temp_session.scalars(select(User)).all()
    }
    assert {u.role for u in users_by_name.values()} == {
        UserRole.ADMIN.value,
        UserRole.SALESPERSON.value,
        UserRole.TECHNICIAN.value,
    }
    for spec in SEED_USERS:
        user = users_by_name[spec.username]
        assert user.is_active is True
        assert user.password_hash != spec.plain_password
        assert verify_password(spec.plain_password, user.password_hash) is True

    # Kiểm tra 3 dòng máy mẫu gồm cả SMARTPHONE và TABLET_SIM
    models = migrated_temp_session.scalars(select(DeviceModel)).all()
    assert len(models) == len(SEED_DEVICE_MODELS)
    assert {m.device_type for m in models} == {
        DeviceType.SMARTPHONE.value,
        DeviceType.TABLET_SIM.value,
    }
    assert all(m.base_market_price > 0 for m in models)
