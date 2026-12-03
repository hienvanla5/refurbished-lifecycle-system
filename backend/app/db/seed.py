import json
import sys
from dataclasses import dataclass
from decimal import Decimal
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

_BACKEND_DIR = Path(__file__).resolve().parents[2]
if str(_BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(_BACKEND_DIR))

from app.core.logging import get_logger, setup_logging  # noqa: E402
from app.core.security import hash_password, verify_password  # noqa: E402
from app.db.session import SessionLocal  # noqa: E402
from app.models import (  # noqa: E402
    DeviceModel,
    DeviceType,
    InspectionCriterion,
    User,
    UserRole,
)

logger = get_logger(__name__)

DEFAULT_CHECKLIST_PATH = _BACKEND_DIR.parent / "docs" / "specs" / "05-checklist-bm02.json"


@dataclass(frozen=True)
class SeedUserSpec:
    """Thông số tài khoản mẫu theo vai trò RBAC."""

    user_id: str
    username: str
    plain_password: str
    full_name: str
    role: UserRole


@dataclass(frozen=True)
class SeedDeviceModelSpec:
    """Thông số dòng máy mẫu ban đầu kèm giá tham chiếu."""

    model_id: str
    device_type: DeviceType
    brand: str
    model_name: str
    storage_capacity: str
    base_market_price: Decimal


@dataclass(frozen=True)
class SeedSummary:
    """Thống kê số bản ghi thêm mới/cập nhật sau khi chạy seed nền."""

    criteria_inserted: int
    criteria_updated: int
    users_inserted: int
    users_updated: int
    device_models_inserted: int
    device_models_updated: int


SEED_USERS: tuple[SeedUserSpec, ...] = (
    SeedUserSpec(
        user_id="usr-seed-admin-01",
        username="admin",
        plain_password="Admin@123",
        full_name="Quản trị viên Hệ thống",
        role=UserRole.ADMIN,
    ),
    SeedUserSpec(
        user_id="usr-seed-sales-01",
        username="salesperson",
        plain_password="Sales@123",
        full_name="Nhân viên Kinh doanh",
        role=UserRole.SALESPERSON,
    ),
    SeedUserSpec(
        user_id="usr-seed-tech-01",
        username="technician",
        plain_password="Tech@123",
        full_name="Kỹ thuật viên Kiểm định",
        role=UserRole.TECHNICIAN,
    ),
)

SEED_DEVICE_MODELS: tuple[SeedDeviceModelSpec, ...] = (
    SeedDeviceModelSpec(
        model_id="mdl-apple-ip14pro-256",
        device_type=DeviceType.SMARTPHONE,
        brand="Apple",
        model_name="iPhone 14 Pro",
        storage_capacity="256GB",
        base_market_price=Decimal("18500000.00"),
    ),
    SeedDeviceModelSpec(
        model_id="mdl-samsung-s23u-256",
        device_type=DeviceType.SMARTPHONE,
        brand="Samsung",
        model_name="Galaxy S23 Ultra",
        storage_capacity="256GB",
        base_market_price=Decimal("16500000.00"),
    ),
    SeedDeviceModelSpec(
        model_id="mdl-apple-ipadair5-64",
        device_type=DeviceType.TABLET_SIM,
        brand="Apple",
        model_name="iPad Air 5 Wi-Fi + 5G",
        storage_capacity="64GB",
        base_market_price=Decimal("12500000.00"),
    ),
)


def load_bm02_criteria(checklist_path: Path = DEFAULT_CHECKLIST_PATH) -> list[dict]:
    """Đọc danh mục chuẩn 25 hạng mục kiểm định BM-02 từ file JSON đặc tả."""
    raw = json.loads(checklist_path.read_text(encoding="utf-8"))
    criteria = raw.get("criteria", raw)
    if len(criteria) != 25:
        raise ValueError(f"Kỳ vọng đủ 25 hạng mục BM-02, nhưng nhận được {len(criteria)}")

    by_id = {item["criteria_id"]: item for item in criteria}
    if "CK25" not in by_id or not by_id["CK25"].get("is_critical"):
        raise ValueError("Hạng mục CK25 bắt buộc phải tồn tại và có is_critical=True")
    return criteria


def seed_inspection_criteria(
    session: Session,
    checklist_path: Path = DEFAULT_CHECKLIST_PATH,
) -> tuple[int, int]:
    """Upsert idempotent 25 tiêu chí kiểm định BM-02 (CK01-CK25)."""
    criteria_items = load_bm02_criteria(checklist_path)
    inserted = 0
    updated = 0

    for item in criteria_items:
        existing = session.get(InspectionCriterion, item["criteria_id"])
        if existing is None:
            session.add(
                InspectionCriterion(
                    criteria_id=item["criteria_id"],
                    group_name=item["group_name"],
                    criteria_name=item["criteria_name"],
                    pass_standard=item["pass_standard"],
                    min_deduction=item["min_deduction"],
                    max_deduction=item["max_deduction"],
                    is_critical=bool(item["is_critical"]),
                    display_order=item["display_order"],
                )
            )
            inserted += 1
            continue

        existing.group_name = item["group_name"]
        existing.criteria_name = item["criteria_name"]
        existing.pass_standard = item["pass_standard"]
        existing.min_deduction = item["min_deduction"]
        existing.max_deduction = item["max_deduction"]
        existing.is_critical = bool(item["is_critical"])
        existing.display_order = item["display_order"]
        updated += 1

    return inserted, updated


def seed_users(session: Session) -> tuple[int, int]:
    """Upsert idempotent 3 tài khoản đại diện vai trò ADMIN, SALESPERSON, TECHNICIAN."""
    inserted = 0
    updated = 0

    for spec in SEED_USERS:
        existing = session.scalar(select(User).where(User.username == spec.username))
        if existing is None:
            session.add(
                User(
                    user_id=spec.user_id,
                    username=spec.username,
                    password_hash=hash_password(spec.plain_password),
                    full_name=spec.full_name,
                    role=spec.role.value,
                    is_active=True,
                )
            )
            inserted += 1
            continue

        existing.full_name = spec.full_name
        existing.role = spec.role.value
        existing.is_active = True
        if not verify_password(spec.plain_password, existing.password_hash):
            existing.password_hash = hash_password(spec.plain_password)
        updated += 1

    return inserted, updated


def seed_device_models(session: Session) -> tuple[int, int]:
    """Upsert idempotent 3 dòng máy mẫu (Smartphone & Tablet hỗ trợ SIM)."""
    inserted = 0
    updated = 0

    for spec in SEED_DEVICE_MODELS:
        existing = session.scalar(
            select(DeviceModel).where(
                DeviceModel.brand == spec.brand,
                DeviceModel.model_name == spec.model_name,
                DeviceModel.storage_capacity == spec.storage_capacity,
            )
        )
        if existing is None:
            session.add(
                DeviceModel(
                    model_id=spec.model_id,
                    device_type=spec.device_type.value,
                    brand=spec.brand,
                    model_name=spec.model_name,
                    storage_capacity=spec.storage_capacity,
                    base_market_price=spec.base_market_price,
                )
            )
            inserted += 1
            continue

        existing.device_type = spec.device_type.value
        existing.base_market_price = spec.base_market_price
        updated += 1

    return inserted, updated


def seed_base_data(
    session: Session,
    checklist_path: Path = DEFAULT_CHECKLIST_PATH,
) -> SeedSummary:
    """Nạp toàn bộ dữ liệu nền BE-010 trong 1 giao dịch idempotent."""
    c_ins, c_upd = seed_inspection_criteria(session, checklist_path=checklist_path)
    u_ins, u_upd = seed_users(session)
    m_ins, m_upd = seed_device_models(session)
    session.commit()
    return SeedSummary(
        criteria_inserted=c_ins,
        criteria_updated=c_upd,
        users_inserted=u_ins,
        users_updated=u_upd,
        device_models_inserted=m_ins,
        device_models_updated=m_upd,
    )


def main() -> None:
    """Điểm vào CLI cho lệnh `make db-seed` (nạp nền BE-010 và kho sớm BE-017)."""
    from app.db.seed_inventory import seed_early_inventory_data

    setup_logging()
    with SessionLocal() as session:
        summary = seed_base_data(session)
        inv_summary = seed_early_inventory_data(session)
    logger.info(
        "Seed BE-010 hoàn tất: criteria(+%d/~%d), users(+%d/~%d), device_models(+%d/~%d) | "
        "Seed BE-017 hoàn tất: models(+%d/~%d), spare_parts(+%d/~%d), compatibilities(+%d/~%d)",
        summary.criteria_inserted,
        summary.criteria_updated,
        summary.users_inserted,
        summary.users_updated,
        summary.device_models_inserted,
        summary.device_models_updated,
        inv_summary.device_models_inserted,
        inv_summary.device_models_updated,
        inv_summary.spare_parts_inserted,
        inv_summary.spare_parts_updated,
        inv_summary.compatibilities_inserted,
        inv_summary.compatibilities_updated,
    )


if __name__ == "__main__":
    main()
