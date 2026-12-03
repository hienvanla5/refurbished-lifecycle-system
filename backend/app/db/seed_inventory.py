import sys
from dataclasses import dataclass
from decimal import Decimal
from pathlib import Path
from uuid import NAMESPACE_DNS, uuid5

from sqlalchemy import select
from sqlalchemy.orm import Session

_BACKEND_DIR = Path(__file__).resolve().parents[2]
if str(_BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(_BACKEND_DIR))

from app.core.logging import get_logger, setup_logging  # noqa: E402
from app.db.seed import SEED_DEVICE_MODELS, SeedDeviceModelSpec, seed_base_data  # noqa: E402
from app.db.session import SessionLocal  # noqa: E402
from app.models import DeviceModel, DeviceType, PartCompatibility, SparePart  # noqa: E402

logger = get_logger(__name__)

_COMPAT_NAMESPACE = uuid5(NAMESPACE_DNS, "refurbished-lifecycle.part-compatibility")

REQUIRED_AI_PART_CATEGORIES: tuple[str, ...] = (
    "PIN",
    "MAN_HINH",
    "CAMERA",
    "IC_BO_MACH",
    "CONG_SAC",
    "AM_THANH",
)


@dataclass(frozen=True)
class SeedSparePartSpec:
    """Thông số linh kiện thay thế trong kho ban đầu phục vụ AI & Định giá (BE-017)."""

    part_id: str
    part_code: str
    part_name: str
    category: str
    unit_price: Decimal
    stock_quantity: int
    min_stock_threshold: int


@dataclass(frozen=True)
class SeedCompatibilitySpec:
    """Ánh xạ N-M linh kiện - dòng máy kèm ghi chú đo kiểm kỹ thuật."""

    part_code: str
    model_id: str
    technical_note: str


@dataclass(frozen=True)
class InventorySeedSummary:
    """Thống kê kết quả upsert idempotent cho BE-017."""

    device_models_inserted: int
    device_models_updated: int
    spare_parts_inserted: int
    spare_parts_updated: int
    compatibilities_inserted: int
    compatibilities_updated: int


SEED_EXTENDED_DEVICE_MODELS: tuple[SeedDeviceModelSpec, ...] = (
    SeedDeviceModelSpec(
        model_id="mdl-apple-ip15pm-256",
        device_type=DeviceType.SMARTPHONE,
        brand="Apple",
        model_name="iPhone 15 Pro Max",
        storage_capacity="256GB",
        base_market_price=Decimal("24500000.00"),
    ),
    SeedDeviceModelSpec(
        model_id="mdl-xiaomi-14-256",
        device_type=DeviceType.SMARTPHONE,
        brand="Xiaomi",
        model_name="Xiaomi 14",
        storage_capacity="256GB",
        base_market_price=Decimal("13800000.00"),
    ),
)

SEED_EARLY_DEVICE_MODELS: tuple[SeedDeviceModelSpec, ...] = (
    *SEED_DEVICE_MODELS,
    *SEED_EXTENDED_DEVICE_MODELS,
)

SEED_SPARE_PARTS: tuple[SeedSparePartSpec, ...] = (
    # --- Nhóm PIN (5) ---
    SeedSparePartSpec(
        part_id="part-bat-ip14p-01",
        part_code="BAT-IP14P-01",
        part_name="Pin iPhone 14 Pro Chính hãng (3200mAh)",
        category="PIN",
        unit_price=Decimal("1250000.00"),
        stock_quantity=12,
        min_stock_threshold=4,
    ),
    SeedSparePartSpec(
        part_id="part-bat-ip15pm-01",
        part_code="BAT-IP15PM-01",
        part_name="Pin iPhone 15 Pro Max Chính hãng (4422mAh)",
        category="PIN",
        unit_price=Decimal("1550000.00"),
        stock_quantity=3,
        min_stock_threshold=5,
    ),
    SeedSparePartSpec(
        part_id="part-bat-s23u-01",
        part_code="BAT-S23U-01",
        part_name="Pin Samsung Galaxy S23 Ultra EB-BS918ABY (5000mAh)",
        category="PIN",
        unit_price=Decimal("1150000.00"),
        stock_quantity=10,
        min_stock_threshold=4,
    ),
    SeedSparePartSpec(
        part_id="part-bat-ipadair5-01",
        part_code="BAT-IPADAIR5-01",
        part_name="Pin iPad Air 5 Wi-Fi + 5G A2589 (7600mAh)",
        category="PIN",
        unit_price=Decimal("1650000.00"),
        stock_quantity=6,
        min_stock_threshold=3,
    ),
    SeedSparePartSpec(
        part_id="part-bat-xm14-01",
        part_code="BAT-XM14-01",
        part_name="Pin Xiaomi 14 BP4Q Chính hãng (4610mAh)",
        category="PIN",
        unit_price=Decimal("890000.00"),
        stock_quantity=9,
        min_stock_threshold=4,
    ),
    # --- Nhóm MAN_HINH (4) ---
    SeedSparePartSpec(
        part_id="part-scr-ip14p-01",
        part_code="SCR-IP14P-01",
        part_name="Cụm màn hình OLED LTPO 120Hz iPhone 14 Pro",
        category="MAN_HINH",
        unit_price=Decimal("6800000.00"),
        stock_quantity=5,
        min_stock_threshold=2,
    ),
    SeedSparePartSpec(
        part_id="part-scr-ip15pm-01",
        part_code="SCR-IP15PM-01",
        part_name="Cụm màn hình Super Retina XDR iPhone 15 Pro Max",
        category="MAN_HINH",
        unit_price=Decimal("8500000.00"),
        stock_quantity=0,
        min_stock_threshold=2,
    ),
    SeedSparePartSpec(
        part_id="part-scr-s23u-01",
        part_code="SCR-S23U-01",
        part_name="Màn hình Dynamic AMOLED 2X Galaxy S23 Ultra",
        category="MAN_HINH",
        unit_price=Decimal("6200000.00"),
        stock_quantity=4,
        min_stock_threshold=2,
    ),
    SeedSparePartSpec(
        part_id="part-scr-xm14-01",
        part_code="SCR-XM14-01",
        part_name="Cụm màn hình LTPO AMOLED Xiaomi 14",
        category="MAN_HINH",
        unit_price=Decimal("3900000.00"),
        stock_quantity=5,
        min_stock_threshold=3,
    ),
    # --- Nhóm CAMERA (2) ---
    SeedSparePartSpec(
        part_id="part-cam-ip14p-01",
        part_code="CAM-IP14P-01",
        part_name="Cụm Camera sau 48MP ProRAW iPhone Pro Series",
        category="CAMERA",
        unit_price=Decimal("3200000.00"),
        stock_quantity=7,
        min_stock_threshold=3,
    ),
    SeedSparePartSpec(
        part_id="part-cam-s23u-01",
        part_code="CAM-S23U-01",
        part_name="Cụm Camera chính & Tele OIS Android Flagship",
        category="CAMERA",
        unit_price=Decimal("3400000.00"),
        stock_quantity=2,
        min_stock_threshold=3,
    ),
    # --- Nhóm IC_BO_MACH (4) ---
    SeedSparePartSpec(
        part_id="part-ic-pmic-338s-01",
        part_code="IC-PMIC-338S-01",
        part_name="IC Nguồn PMIC Apple 338S00819",
        category="IC_BO_MACH",
        unit_price=Decimal("650000.00"),
        stock_quantity=14,
        min_stock_threshold=5,
    ),
    SeedSparePartSpec(
        part_id="part-ic-u2-hydra-01",
        part_code="IC-U2-HYDRA-01",
        part_name="IC Sạc & Quản lý nguồn USB SN2611A0",
        category="IC_BO_MACH",
        unit_price=Decimal("580000.00"),
        stock_quantity=3,
        min_stock_threshold=5,
    ),
    SeedSparePartSpec(
        part_id="part-ic-bb-sdr735-01",
        part_code="IC-BB-SDR735-01",
        part_name="IC Sóng Baseband Qualcomm SDR735 (5G RF)",
        category="IC_BO_MACH",
        unit_price=Decimal("850000.00"),
        stock_quantity=8,
        min_stock_threshold=3,
    ),
    SeedSparePartSpec(
        part_id="part-ic-pm8550-01",
        part_code="IC-PMIC-PM8550-01",
        part_name="IC Nguồn Qualcomm PM8550 (Snapdragon 8 Gen 2/3)",
        category="IC_BO_MACH",
        unit_price=Decimal("620000.00"),
        stock_quantity=0,
        min_stock_threshold=4,
    ),
    # --- Nhóm CONG_SAC (3) ---
    SeedSparePartSpec(
        part_id="part-chg-ip14p-01",
        part_code="CHG-IP14P-01",
        part_name="Cụm cáp chân sạc Lightning iPhone 14 Pro",
        category="CONG_SAC",
        unit_price=Decimal("550000.00"),
        stock_quantity=15,
        min_stock_threshold=5,
    ),
    SeedSparePartSpec(
        part_id="part-chg-ip15pm-01",
        part_code="CHG-IP15PM-01",
        part_name="Cụm cáp chân sạc USB-C Apple 15 Pro Max / iPad Air 5",
        category="CONG_SAC",
        unit_price=Decimal("780000.00"),
        stock_quantity=9,
        min_stock_threshold=4,
    ),
    SeedSparePartSpec(
        part_id="part-chg-s23u-01",
        part_code="CHG-S23U-01",
        part_name="Bo mạch cụm chân sạc USB-C S23 Ultra / Xiaomi 14",
        category="CONG_SAC",
        unit_price=Decimal("680000.00"),
        stock_quantity=11,
        min_stock_threshold=4,
    ),
    # --- Nhóm AM_THANH (2) ---
    SeedSparePartSpec(
        part_id="part-spk-apple-01",
        part_code="SPK-APPLE-01",
        part_name="Cụm loa ngoài & Mic thoại thiết bị Apple",
        category="AM_THANH",
        unit_price=Decimal("720000.00"),
        stock_quantity=9,
        min_stock_threshold=3,
    ),
    SeedSparePartSpec(
        part_id="part-spk-android-01",
        part_code="SPK-ANDROID-01",
        part_name="Cụm loa ngoài & Mic chống ồn Android Flagship",
        category="AM_THANH",
        unit_price=Decimal("480000.00"),
        stock_quantity=10,
        min_stock_threshold=4,
    ),
)

SEED_PART_COMPATIBILITIES: tuple[SeedCompatibilitySpec, ...] = (
    # PIN
    SeedCompatibilitySpec(
        "BAT-IP14P-01",
        "mdl-apple-ip14pro-256",
        "Đo cell >= 3.85V và sang cổ cáp BMS nếu giữ báo phần trăm pin.",
    ),
    SeedCompatibilitySpec(
        "BAT-IP15PM-01",
        "mdl-apple-ip15pm-256",
        "Tồn kho dưới ngưỡng cảnh báo (stock <= 5); kiểm tra chu kỳ 0 lần trước lắp.",
    ),
    SeedCompatibilitySpec(
        "BAT-S23U-01",
        "mdl-samsung-s23u-256",
        "Hỗ trợ sạc nhanh Super Fast Charging 45W, dán keo khung chuẩn nhiệt.",
    ),
    SeedCompatibilitySpec(
        "BAT-IPADAIR5-01",
        "mdl-apple-ipadair5-64",
        "Kiểm tra dòng standby < 15mA trước khi ép lại màn hình iPad Air 5.",
    ),
    SeedCompatibilitySpec(
        "BAT-XM14-01",
        "mdl-xiaomi-14-256",
        "Hỗ trợ HyperCharge 90W; đo tổng trở chân nhận diện NTC (~10k Ohm).",
    ),
    # MAN_HINH
    SeedCompatibilitySpec(
        "SCR-IP14P-01",
        "mdl-apple-ip14pro-256",
        "Bắt buộc sao chép mã True Tone và kiểm tra điểm sáng trên nền xám 5%.",
    ),
    SeedCompatibilitySpec(
        "SCR-IP15PM-01",
        "mdl-apple-ip15pm-256",
        "Hết hàng trong kho (stock = 0) — cần báo quản lý nhập trước khi duyệt thay.",
    ),
    SeedCompatibilitySpec(
        "SCR-S23U-01",
        "mdl-samsung-s23u-256",
        "Kiểm tra vân tay siêu âm dưới màn hình và tần số quét 120Hz sau lắp.",
    ),
    SeedCompatibilitySpec(
        "SCR-XM14-01",
        "mdl-xiaomi-14-256",
        "Hiệu chuẩn lại cảm biến vân tay quang học qua menu CIT sau thay màn hình.",
    ),
    # CAMERA
    SeedCompatibilitySpec(
        "CAM-IP14P-01",
        "mdl-apple-ip14pro-256",
        "Kiểm tra lấy nét LiDAR và chống rung quang học OIS khi quay 4K 60fps.",
    ),
    SeedCompatibilitySpec(
        "CAM-IP14P-01",
        "mdl-apple-ip15pm-256",
        "Cụm cảm biến 48MP tương thích sửa cụm chính; kiểm tra cáp đồng bộ I2C.",
    ),
    SeedCompatibilitySpec(
        "CAM-S23U-01",
        "mdl-samsung-s23u-256",
        "Tồn kho thấp (stock <= 3); test zoom quang 3x/10x không rung giật.",
    ),
    SeedCompatibilitySpec(
        "CAM-S23U-01",
        "mdl-xiaomi-14-256",
        "Cụm OIS tương thích bảo trì cảm biến quang; kiểm tra tổng trở đường MIPI.",
    ),
    # IC_BO_MACH
    SeedCompatibilitySpec(
        "IC-PMIC-338S-01",
        "mdl-apple-ip14pro-256",
        "Đo chạm áp PP_VDD_MAIN & PP_VDD_BOOST trước khi đóng IC PMIC mới.",
    ),
    SeedCompatibilitySpec(
        "IC-PMIC-338S-01",
        "mdl-apple-ip15pm-256",
        "Đo áp cấp PMIC khởi động (0.12A–0.35A); khò chân BGA ở 330°C.",
    ),
    SeedCompatibilitySpec(
        "IC-PMIC-338S-01",
        "mdl-apple-ipadair5-64",
        "Kiểm tra áp LDO cấp cho màn hình và khối nguồn phụ trên main M1.",
    ),
    SeedCompatibilitySpec(
        "IC-U2-HYDRA-01",
        "mdl-apple-ip14pro-256",
        "Thay khi ăn dòng chờ 0.08A–0.2A hoặc không nhận sạc/kết nối máy tính.",
    ),
    SeedCompatibilitySpec(
        "IC-U2-HYDRA-01",
        "mdl-apple-ipadair5-64",
        "Tồn kho dưới ngưỡng (stock = 3); đo đường CC1/CC2 trước khi thay IC sạc.",
    ),
    SeedCompatibilitySpec(
        "IC-BB-SDR735-01",
        "mdl-samsung-s23u-256",
        "Kiểm tra áp RF 1.8V và trạng thái mất IMEI/sóng 5G chập chờn do rơi va đập.",
    ),
    SeedCompatibilitySpec(
        "IC-BB-SDR735-01",
        "mdl-xiaomi-14-256",
        "Đo chân anten RF và sóng SIM 4G/5G trước khi hoàn tất sửa chữa.",
    ),
    SeedCompatibilitySpec(
        "IC-PMIC-PM8550-01",
        "mdl-samsung-s23u-256",
        "Hiện hết hàng (stock = 0) — thay khi máy sập nguồn nóng IC hoặc không lên dòng.",
    ),
    SeedCompatibilitySpec(
        "IC-PMIC-PM8550-01",
        "mdl-xiaomi-14-256",
        "Hiện hết hàng (stock = 0) — kiểm tra áp cấp CPU Snapdragon trước đặt linh kiện.",
    ),
    # CONG_SAC
    SeedCompatibilitySpec(
        "CHG-IP14P-01",
        "mdl-apple-ip14pro-256",
        "Kiểm tra sạc nhanh PD 20W và mic đàm thoại tích hợp trên cụm cáp sạc.",
    ),
    SeedCompatibilitySpec(
        "CHG-IP15PM-01",
        "mdl-apple-ip15pm-256",
        "Test nhận truyền dữ liệu USB 3.0 10Gbps và sạc PD 27W hai chiều.",
    ),
    SeedCompatibilitySpec(
        "CHG-IP15PM-01",
        "mdl-apple-ipadair5-64",
        "Đo tổng trở chân USB-C CC1/CC2 và test xuất hình ảnh DisplayPort.",
    ),
    SeedCompatibilitySpec(
        "CHG-S23U-01",
        "mdl-samsung-s23u-256",
        "Tích hợp khay SIM và mic dưới; test sạc nhanh 45W không báo ẩm chân sạc.",
    ),
    SeedCompatibilitySpec(
        "CHG-S23U-01",
        "mdl-xiaomi-14-256",
        "Test nhận sạc nhanh ổn định và tín hiệu mic ghi âm chân sạc.",
    ),
    # AM_THANH
    SeedCompatibilitySpec(
        "SPK-APPLE-01",
        "mdl-apple-ip14pro-256",
        "Kiểm tra âm lượng loa ngoài không rè và dải tần stereo với loa trên.",
    ),
    SeedCompatibilitySpec(
        "SPK-APPLE-01",
        "mdl-apple-ip15pm-256",
        "Vệ sinh lưới chắn bụi và kiểm tra độ kín zoăng chống nước sau thay.",
    ),
    SeedCompatibilitySpec(
        "SPK-APPLE-01",
        "mdl-apple-ipadair5-64",
        "Kiểm tra cân bằng loa trái/phải khi phát âm thanh đa kênh.",
    ),
    SeedCompatibilitySpec(
        "SPK-ANDROID-01",
        "mdl-samsung-s23u-256",
        "Test loa Dolby Atmos và mic chống ồn khi gọi VoLTE/VoWiFi.",
    ),
    SeedCompatibilitySpec(
        "SPK-ANDROID-01",
        "mdl-xiaomi-14-256",
        "Kiểm tra trở kháng loa (~8 Ohm) và độ nhạy mic đàm thoại.",
    ),
)


def seed_early_device_models(session: Session) -> tuple[int, int]:
    """Upsert idempotent đủ 5 dòng máy phổ biến phục vụ định giá và AI."""
    inserted = 0
    updated = 0

    for spec in SEED_EARLY_DEVICE_MODELS:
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

    session.flush()
    return inserted, updated


def seed_spare_parts(session: Session) -> tuple[int, int]:
    """Upsert idempotent 20 linh kiện kho kèm đơn giá, tồn kho và ngưỡng cảnh báo."""
    inserted = 0
    updated = 0

    for spec in SEED_SPARE_PARTS:
        existing = session.scalar(select(SparePart).where(SparePart.part_code == spec.part_code))
        if existing is None:
            session.add(
                SparePart(
                    part_id=spec.part_id,
                    part_code=spec.part_code,
                    part_name=spec.part_name,
                    category=spec.category,
                    unit_price=spec.unit_price,
                    stock_quantity=spec.stock_quantity,
                    min_stock_threshold=spec.min_stock_threshold,
                )
            )
            inserted += 1
            continue

        existing.part_name = spec.part_name
        existing.category = spec.category
        existing.unit_price = spec.unit_price
        existing.stock_quantity = spec.stock_quantity
        existing.min_stock_threshold = spec.min_stock_threshold
        updated += 1

    session.flush()
    return inserted, updated


def seed_part_compatibilities(session: Session) -> tuple[int, int]:
    """Upsert idempotent toàn bộ ánh xạ N-M linh kiện - dòng máy theo model_id & part_code."""
    parts_by_code = {
        part.part_code: part.part_id
        for part in session.scalars(select(SparePart)).all()
    }
    models_by_id = {
        model.model_id: model
        for model in session.scalars(select(DeviceModel)).all()
    }

    inserted = 0
    updated = 0

    for spec in SEED_PART_COMPATIBILITIES:
        part_id = parts_by_code.get(spec.part_code)
        if part_id is None:
            raise ValueError(f"Không tìm thấy spare_part với part_code={spec.part_code}")
        if spec.model_id not in models_by_id:
            raise ValueError(f"Không tìm thấy device_model với model_id={spec.model_id}")

        existing = session.scalar(
            select(PartCompatibility).where(
                PartCompatibility.part_id == part_id,
                PartCompatibility.model_id == spec.model_id,
            )
        )
        if existing is None:
            session.add(
                PartCompatibility(
                    compatibility_id=str(uuid5(_COMPAT_NAMESPACE, f"{part_id}:{spec.model_id}")),
                    part_id=part_id,
                    model_id=spec.model_id,
                    technical_note=spec.technical_note,
                )
            )
            inserted += 1
            continue

        existing.technical_note = spec.technical_note
        updated += 1

    return inserted, updated


def seed_early_inventory_data(session: Session) -> InventorySeedSummary:
    """Nạp toàn bộ dữ liệu kho linh kiện & tương thích tối thiểu BE-017 trong 1 transaction."""
    m_ins, m_upd = seed_early_device_models(session)
    p_ins, p_upd = seed_spare_parts(session)
    c_ins, c_upd = seed_part_compatibilities(session)
    session.commit()
    return InventorySeedSummary(
        device_models_inserted=m_ins,
        device_models_updated=m_upd,
        spare_parts_inserted=p_ins,
        spare_parts_updated=p_upd,
        compatibilities_inserted=c_ins,
        compatibilities_updated=c_upd,
    )


def main() -> None:
    """Điểm vào CLI nạp dữ liệu nền + kho linh kiện sớm BE-017."""
    setup_logging()
    with SessionLocal() as session:
        seed_base_data(session)
        summary = seed_early_inventory_data(session)
    logger.info(
        "Seed BE-017 hoàn tất: models(+%d/~%d), spare_parts(+%d/~%d), compatibilities(+%d/~%d)",
        summary.device_models_inserted,
        summary.device_models_updated,
        summary.spare_parts_inserted,
        summary.spare_parts_updated,
        summary.compatibilities_inserted,
        summary.compatibilities_updated,
    )


if __name__ == "__main__":
    main()
