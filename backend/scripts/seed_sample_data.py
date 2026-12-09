"""Script nạp tập dữ liệu mẫu toàn hệ thống quy mô PI 4.2 (BE-033 + AI-011).

Chạy thủ công:
    backend/venv/Scripts/python.exe backend/scripts/seed_sample_data.py
Hoặc qua Makefile:
    make db-seed-full

Đặc tính cốt lõi:
- Idempotent tuyệt đối: chạy lặp lại 2+ lần trên cùng CSDL không sinh trùng bản ghi, không lỗi
  khóa ngoại/CHECK/Partial Unique Index và không vi phạm 3 Trigger khóa bất biến BR-04.
- Dùng dải mã riêng (`REC-SEED-*`, `INV-SEED-*`, `WAR-SEED-*`, IMEI `3592...`) nên an toàn
  khi chạy trên CSDL trống đã migrate lẫn CSDL đang có sẵn dữ liệu demo/nghiệp vụ.
- Quy mô phủ đủ 14 bảng 3NF (Mục 4.3.1 PI 4.2):
  - `9` tài khoản nhân sự (3 tài khoản nền + 6 nhân sự mở rộng, có tài khoản bị khóa).
  - `65` khách hàng (`SELLER`, `BUYER`, `BOTH`).
  - `12` dòng máy (`9` Smartphone + `3` Tablet SIM) và `25` tiêu chí `BM-02` (`CK01–CK25`).
  - `56` linh kiện kho (`>= 50`) thuộc đủ 6 nhóm AI (`PIN`, `MAN_HINH`, `CAMERA`, `IC_BO_MACH`,
    `CONG_SAC`, `AM_THANH`) gồm cả còn hàng, tồn thấp và `8` linh kiện hết hàng (`stock = 0`)
    trải khắp 6 nhóm cùng `>= 110` ánh xạ `part_compatibilities` (AI-011).
  - `120` thiết bị (`>= 100`) phân bổ đủ cả 9 trạng thái vòng đời BR-02, có `3` cặp thu mua lại
    IMEI cũ (BR-01 Partial Unique Index), đủ 4 ảnh góc PNG thật trong `UPLOAD_DIR/seed_assets`
    (TR-01) và token `qr_code` 64 ký tự hex cho mọi máy đã khóa/sẵn sàng bán/đã bán/bảo hành.
  - `220` phiếu kiểm định (`>= 200`) × `25` chi tiết (`5.500` dòng `inspection_details`), điểm/hạng/
    giá đề xuất tính 100% trực tiếp qua `InspectionPricingService.evaluate(...)` (BR-03), khóa bất
    biến đúng thứ tự insert cha/con rồi mới bật `is_locked = True` (BR-04).
  - `54` hóa đơn bán lẻ (`>= 50`) với hạn bảo hành khớp `A=12 / B=6 / C=3` tháng (TR-07) & `60`
    phiếu bảo hành (`>= 50`, tuân thủ `idx_warranty_open_unique` và ràng buộc `REPAIRING` có KTV).
  - Nhật ký `audit_logs` đầy đủ và tuyệt đối sạch PII / mật khẩu (BR-06).
"""

from __future__ import annotations

import sys
from dataclasses import dataclass
from datetime import datetime, timedelta
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path
from uuid import NAMESPACE_DNS, uuid5

from PIL import Image, ImageDraw
from sqlalchemy import func, select
from sqlalchemy.orm import Session

_BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(_BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(_BACKEND_DIR))

from app.core.config import settings  # noqa: E402
from app.core.logging import get_logger, setup_logging  # noqa: E402
from app.core.security import hash_password  # noqa: E402
from app.db.seed import (  # noqa: E402
    SeedDeviceModelSpec,
    seed_base_data,
)
from app.db.seed_inventory import (  # noqa: E402
    REQUIRED_AI_PART_CATEGORIES,
    SeedCompatibilitySpec,
    SeedSparePartSpec,
    seed_early_inventory_data,
)
from app.db.session import SessionLocal  # noqa: E402
from app.models import (  # noqa: E402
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
from app.services.inspection_pricing_service import (  # noqa: E402
    CriterionRuleBound,
    InspectionPricingService,
    ScoringItemInput,
)
from app.services.sales_service import SalesService  # noqa: E402

logger = get_logger(__name__)

_SAMPLE_NS = uuid5(NAMESPACE_DNS, "refurbished-lifecycle.full-sample-data.v1")
_BASE_ANCHOR_UTC = datetime(2026, 12, 8, 16, 0, 0)
_TWO_PLACES = Decimal("0.01")
_FOUR_ANGLES: tuple[ImageType, ...] = (
    ImageType.FRONT,
    ImageType.BACK,
    ImageType.LEFT_EDGE,
    ImageType.RIGHT_EDGE,
)

# ---------------------------------------------------------------------------
# 1. Danh mục nhân sự, dòng máy, linh kiện & tương thích mở rộng (BE-033/AI-011)
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class ExtendedUserSpec:
    user_id: str
    username: str
    plain_password: str
    full_name: str
    role: UserRole
    is_active: bool = True


EXTRA_STAFF_USERS: tuple[ExtendedUserSpec, ...] = (
    ExtendedUserSpec(
        user_id="usr-seed-admin-02",
        username="admin_ops",
        plain_password="Staff@123",
        full_name="Trần Quốc Bảo",
        role=UserRole.ADMIN,
        is_active=True,
    ),
    ExtendedUserSpec(
        user_id="usr-seed-sales-02",
        username="sales_lan",
        plain_password="Staff@123",
        full_name="Nguyễn Thị Ngọc Lan",
        role=UserRole.SALESPERSON,
        is_active=True,
    ),
    ExtendedUserSpec(
        user_id="usr-seed-sales-03",
        username="sales_minh",
        plain_password="Staff@123",
        full_name="Lê Hoàng Minh",
        role=UserRole.SALESPERSON,
        is_active=True,
    ),
    ExtendedUserSpec(
        user_id="usr-seed-tech-02",
        username="tech_nam",
        plain_password="Staff@123",
        full_name="Phạm Văn Nam",
        role=UserRole.TECHNICIAN,
        is_active=True,
    ),
    ExtendedUserSpec(
        user_id="usr-seed-tech-03",
        username="tech_huy",
        plain_password="Staff@123",
        full_name="Đỗ Quang Huy",
        role=UserRole.TECHNICIAN,
        is_active=True,
    ),
    ExtendedUserSpec(
        user_id="usr-seed-tech-04",
        username="tech_cuong",
        plain_password="Staff@123",
        full_name="Vũ Mạnh Cường",
        role=UserRole.TECHNICIAN,
        is_active=False,
    ),
)

FULL_SEED_EXTRA_MODELS: tuple[SeedDeviceModelSpec, ...] = (
    SeedDeviceModelSpec(
        model_id="mdl-apple-ip13pro-128",
        device_type=DeviceType.SMARTPHONE,
        brand="Apple",
        model_name="iPhone 13 Pro",
        storage_capacity="128GB",
        base_market_price=Decimal("13500000.00"),
    ),
    SeedDeviceModelSpec(
        model_id="mdl-apple-ip14pm-256",
        device_type=DeviceType.SMARTPHONE,
        brand="Apple",
        model_name="iPhone 14 Pro Max",
        storage_capacity="256GB",
        base_market_price=Decimal("20500000.00"),
    ),
    SeedDeviceModelSpec(
        model_id="mdl-samsung-s24u-256",
        device_type=DeviceType.SMARTPHONE,
        brand="Samsung",
        model_name="Galaxy S24 Ultra",
        storage_capacity="256GB",
        base_market_price=Decimal("23500000.00"),
    ),
    SeedDeviceModelSpec(
        model_id="mdl-samsung-tabs9-128",
        device_type=DeviceType.TABLET_SIM,
        brand="Samsung",
        model_name="Galaxy Tab S9 5G",
        storage_capacity="128GB",
        base_market_price=Decimal("15200000.00"),
    ),
    SeedDeviceModelSpec(
        model_id="mdl-apple-ipadprom2-128",
        device_type=DeviceType.TABLET_SIM,
        brand="Apple",
        model_name="iPad Pro 11 M2 Wi-Fi + 5G",
        storage_capacity="128GB",
        base_market_price=Decimal("18800000.00"),
    ),
    SeedDeviceModelSpec(
        model_id="mdl-xiaomi-13pro-256",
        device_type=DeviceType.SMARTPHONE,
        brand="Xiaomi",
        model_name="Xiaomi 13 Pro",
        storage_capacity="256GB",
        base_market_price=Decimal("11500000.00"),
    ),
    SeedDeviceModelSpec(
        model_id="mdl-oppo-findx6p-256",
        device_type=DeviceType.SMARTPHONE,
        brand="OPPO",
        model_name="Find X6 Pro",
        storage_capacity="256GB",
        base_market_price=Decimal("12900000.00"),
    ),
)

FULL_SEED_MODEL_IDS: tuple[str, ...] = (
    "mdl-apple-ip14pro-256",
    "mdl-samsung-s23u-256",
    "mdl-apple-ipadair5-64",
    "mdl-apple-ip15pm-256",
    "mdl-xiaomi-14-256",
    *(spec.model_id for spec in FULL_SEED_EXTRA_MODELS),
)

# 36 linh kiện mở rộng (+ 20 nền BE-017 = 56 linh kiện đủ 6 nhóm AI, gồm 8 stock=0 & 9 low-stock)
FULL_SEED_EXTRA_PARTS: tuple[SeedSparePartSpec, ...] = (
    # --- PIN (6 mới -> tổng 11) ---
    SeedSparePartSpec(
        part_id="part-bat-ip13p-01",
        part_code="BAT-IP13P-01",
        part_name="Pin iPhone 13 Pro Chính hãng (3095mAh)",
        category="PIN",
        unit_price=Decimal("1050000.00"),
        stock_quantity=14,
        min_stock_threshold=4,
    ),
    SeedSparePartSpec(
        part_id="part-bat-ip14pm-01",
        part_code="BAT-IP14PM-01",
        part_name="Pin iPhone 14 Pro Max Chính hãng (4323mAh)",
        category="PIN",
        unit_price=Decimal("1380000.00"),
        stock_quantity=11,
        min_stock_threshold=4,
    ),
    SeedSparePartSpec(
        part_id="part-bat-s24u-01",
        part_code="BAT-S24U-01",
        part_name="Pin Samsung Galaxy S24 Ultra EB-BS928ABY (5000mAh)",
        category="PIN",
        unit_price=Decimal("1290000.00"),
        stock_quantity=0,
        min_stock_threshold=4,
    ),
    SeedSparePartSpec(
        part_id="part-bat-tabs9-01",
        part_code="BAT-TABS9-01",
        part_name="Pin Samsung Galaxy Tab S9 5G EB-BX716ABY (8400mAh)",
        category="PIN",
        unit_price=Decimal("1750000.00"),
        stock_quantity=3,
        min_stock_threshold=4,
    ),
    SeedSparePartSpec(
        part_id="part-bat-ipadpm2-01",
        part_code="BAT-IPADPM2-01",
        part_name="Pin iPad Pro 11 M2 A2759 Chính hãng (7538mAh)",
        category="PIN",
        unit_price=Decimal("1950000.00"),
        stock_quantity=7,
        min_stock_threshold=3,
    ),
    SeedSparePartSpec(
        part_id="part-bat-xm13-op6-01",
        part_code="BAT-XM13P-OP6P-01",
        part_name="Pin Cell kép sạc siêu nhanh 100W-120W Xiaomi 13 Pro / Find X6 Pro",
        category="PIN",
        unit_price=Decimal("980000.00"),
        stock_quantity=9,
        min_stock_threshold=4,
    ),
    # --- MAN_HINH (6 mới -> tổng 10) ---
    SeedSparePartSpec(
        part_id="part-scr-ip13p-01",
        part_code="SCR-IP13P-01",
        part_name="Cụm màn hình OLED ProMotion 120Hz iPhone 13 Pro",
        category="MAN_HINH",
        unit_price=Decimal("5400000.00"),
        stock_quantity=6,
        min_stock_threshold=3,
    ),
    SeedSparePartSpec(
        part_id="part-scr-ip14pm-01",
        part_code="SCR-IP14PM-01",
        part_name="Cụm màn hình OLED LTPO 120Hz iPhone 14 Pro Max",
        category="MAN_HINH",
        unit_price=Decimal("7400000.00"),
        stock_quantity=2,
        min_stock_threshold=3,
    ),
    SeedSparePartSpec(
        part_id="part-scr-s24u-01",
        part_code="SCR-S24U-01",
        part_name="Màn hình Dynamic AMOLED 2X Chống chói Galaxy S24 Ultra",
        category="MAN_HINH",
        unit_price=Decimal("7600000.00"),
        stock_quantity=4,
        min_stock_threshold=2,
    ),
    SeedSparePartSpec(
        part_id="part-scr-ipad-11-01",
        part_code="SCR-IPAD11-01",
        part_name="Cụm màn hình Liquid Retina 11 inch iPad Air 5 / iPad Pro M2",
        category="MAN_HINH",
        unit_price=Decimal("5900000.00"),
        stock_quantity=5,
        min_stock_threshold=2,
    ),
    SeedSparePartSpec(
        part_id="part-scr-tabs9-01",
        part_code="SCR-TABS9-01",
        part_name="Cụm màn hình Dynamic AMOLED 2X 11 inch Galaxy Tab S9 5G",
        category="MAN_HINH",
        unit_price=Decimal("5600000.00"),
        stock_quantity=0,
        min_stock_threshold=2,
    ),
    SeedSparePartSpec(
        part_id="part-scr-xm13-op6-01",
        part_code="SCR-XM13P-OP6P-01",
        part_name="Cụm màn hình LTPO AMOLED QHD+ Xiaomi 13 Pro / Find X6 Pro",
        category="MAN_HINH",
        unit_price=Decimal("4600000.00"),
        stock_quantity=6,
        min_stock_threshold=3,
    ),
    # --- CAMERA (6 mới -> tổng 8) ---
    SeedSparePartSpec(
        part_id="part-cam-ip13p-01",
        part_code="CAM-IP13P-01",
        part_name="Cụm Camera sau 3 ống kính Tele 3x iPhone 13 Pro",
        category="CAMERA",
        unit_price=Decimal("2650000.00"),
        stock_quantity=8,
        min_stock_threshold=3,
    ),
    SeedSparePartSpec(
        part_id="part-cam-ip14pm-01",
        part_code="CAM-IP14PM-01",
        part_name="Cụm Camera sau 48MP LiDAR iPhone 14 Pro Max",
        category="CAMERA",
        unit_price=Decimal("3350000.00"),
        stock_quantity=6,
        min_stock_threshold=3,
    ),
    SeedSparePartSpec(
        part_id="part-cam-s24u-01",
        part_code="CAM-S24U-01",
        part_name="Cụm Camera 200MP & Tele Periscope 5x Galaxy S24 Ultra",
        category="CAMERA",
        unit_price=Decimal("3950000.00"),
        stock_quantity=0,
        min_stock_threshold=3,
    ),
    SeedSparePartSpec(
        part_id="part-cam-tablet-01",
        part_code="CAM-TABLET-01",
        part_name="Cụm Camera sau 12MP & cảm biến LiDAR iPad / Galaxy Tab S9",
        category="CAMERA",
        unit_price=Decimal("1850000.00"),
        stock_quantity=5,
        min_stock_threshold=3,
    ),
    SeedSparePartSpec(
        part_id="part-cam-front-apple-01",
        part_code="CAM-FRONT-APPLE-01",
        part_name="Cụm Camera trước 12MP TrueDepth iPhone 13/14/15 Pro Series",
        category="CAMERA",
        unit_price=Decimal("1650000.00"),
        stock_quantity=9,
        min_stock_threshold=4,
    ),
    SeedSparePartSpec(
        part_id="part-cam-android-1in-01",
        part_code="CAM-LEICA-1IN-01",
        part_name="Cụm Camera cảm biến 1-inch OIS Xiaomi 13 Pro / Find X6 Pro",
        category="CAMERA",
        unit_price=Decimal("2950000.00"),
        stock_quantity=3,
        min_stock_threshold=4,
    ),
    # --- IC_BO_MACH (7 mới -> tổng 11) ---
    SeedSparePartSpec(
        part_id="part-ic-tristar-u2-02",
        part_code="IC-TRISTAR-U2-02",
        part_name="IC Sạc & USB Controller U2/Hydra CBTL1616A0 Apple Series",
        category="IC_BO_MACH",
        unit_price=Decimal("590000.00"),
        stock_quantity=12,
        min_stock_threshold=4,
    ),
    SeedSparePartSpec(
        part_id="part-ic-pmic-338s-m2",
        part_code="IC-PMIC-338SM2-01",
        part_name="IC Nguồn PMIC Apple 338S00942 dòng M2 / A16 / A17",
        category="IC_BO_MACH",
        unit_price=Decimal("780000.00"),
        stock_quantity=9,
        min_stock_threshold=4,
    ),
    SeedSparePartSpec(
        part_id="part-ic-audio-cs42l84",
        part_code="IC-AUDIO-CS42L84-01",
        part_name="IC Audio Codec CS42L84 xử lý âm thanh thoại & micro",
        category="IC_BO_MACH",
        unit_price=Decimal("490000.00"),
        stock_quantity=11,
        min_stock_threshold=4,
    ),
    SeedSparePartSpec(
        part_id="part-ic-wifi-bcm4388",
        part_code="IC-WIFI-BCM4388-01",
        part_name="IC Wi-Fi 6E & Bluetooth 5.3 Broadcom BCM4388",
        category="IC_BO_MACH",
        unit_price=Decimal("640000.00"),
        stock_quantity=2,
        min_stock_threshold=4,
    ),
    SeedSparePartSpec(
        part_id="part-ic-bb-sdx70-01",
        part_code="IC-BB-SDX70-01",
        part_name="IC Sóng Baseband 5G Qualcomm Snapdragon X70/X75 RF",
        category="IC_BO_MACH",
        unit_price=Decimal("920000.00"),
        stock_quantity=0,
        min_stock_threshold=3,
    ),
    SeedSparePartSpec(
        part_id="part-ic-pmic-s2mps26",
        part_code="IC-PMIC-S2MPS26-01",
        part_name="IC Nguồn PMIC Samsung S2MPS26 & quản lý sạc nhanh 45W",
        category="IC_BO_MACH",
        unit_price=Decimal("680000.00"),
        stock_quantity=10,
        min_stock_threshold=4,
    ),
    SeedSparePartSpec(
        part_id="part-ic-disp-tps65651",
        part_code="IC-DISP-TPS65651-01",
        part_name="IC Cấp áp màn hình OLED & Đèn nền TPS65651",
        category="IC_BO_MACH",
        unit_price=Decimal("450000.00"),
        stock_quantity=13,
        min_stock_threshold=5,
    ),
    # --- CONG_SAC (5 mới -> tổng 8) ---
    SeedSparePartSpec(
        part_id="part-chg-ip13-14pm-01",
        part_code="CHG-IP13P-14PM-01",
        part_name="Cụm cáp chân sạc Lightning & Mic iPhone 13 Pro / 14 Pro Max",
        category="CONG_SAC",
        unit_price=Decimal("580000.00"),
        stock_quantity=14,
        min_stock_threshold=5,
    ),
    SeedSparePartSpec(
        part_id="part-chg-s24u-tabs9-01",
        part_code="CHG-S24U-TABS9-01",
        part_name="Bo cụm chân sạc USB-C 3.2 & Khay SIM Galaxy S24 Ultra / Tab S9",
        category="CONG_SAC",
        unit_price=Decimal("760000.00"),
        stock_quantity=8,
        min_stock_threshold=4,
    ),
    SeedSparePartSpec(
        part_id="part-chg-ipadpm2-01",
        part_code="CHG-IPADPM2-01",
        part_name="Cụm cổng sạc USB-C Thunderbolt 4 iPad Pro 11 M2",
        category="CONG_SAC",
        unit_price=Decimal("920000.00"),
        stock_quantity=0,
        min_stock_threshold=3,
    ),
    SeedSparePartSpec(
        part_id="part-chg-xm13-op6-01",
        part_code="CHG-XM13P-OP6P-01",
        part_name="Bo chân sạc USB-C siêu nhanh 100W Xiaomi 13 Pro / Find X6 Pro",
        category="CONG_SAC",
        unit_price=Decimal("520000.00"),
        stock_quantity=11,
        min_stock_threshold=4,
    ),
    SeedSparePartSpec(
        part_id="part-chg-magsafe-01",
        part_code="CHG-MAGSAFE-COIL-01",
        part_name="Cụm cuộn sạc không dây NFC / MagSafe Qi2 đa dòng Flagship",
        category="CONG_SAC",
        unit_price=Decimal("690000.00"),
        stock_quantity=3,
        min_stock_threshold=4,
    ),
    # --- AM_THANH (6 mới -> tổng 8) ---
    SeedSparePartSpec(
        part_id="part-spk-ear-apple-01",
        part_code="SPK-EAR-APPLE-01",
        part_name="Cụm Loa thoại trên & Cảm biến tiệm cận iPhone 13/14/15 Pro",
        category="AM_THANH",
        unit_price=Decimal("540000.00"),
        stock_quantity=12,
        min_stock_threshold=4,
    ),
    SeedSparePartSpec(
        part_id="part-spk-bot-ip14pm",
        part_code="SPK-BOT-IP14PM-01",
        part_name="Cụm Loa ngoài dưới Stereo iPhone 13 Pro / 14 Pro Max",
        category="AM_THANH",
        unit_price=Decimal("680000.00"),
        stock_quantity=10,
        min_stock_threshold=4,
    ),
    SeedSparePartSpec(
        part_id="part-spk-quad-ipad-01",
        part_code="SPK-QUAD-IPAD-01",
        part_name="Bộ loa ngoài Stereo Quad-Speaker iPad Air 5 / iPad Pro M2",
        category="AM_THANH",
        unit_price=Decimal("950000.00"),
        stock_quantity=2,
        min_stock_threshold=3,
    ),
    SeedSparePartSpec(
        part_id="part-spk-s24u-tabs9",
        part_code="SPK-S24U-TABS9-01",
        part_name="Cụm loa AKG Dolby Atmos & Mic chống ồn Galaxy S24 Ultra / Tab S9",
        category="AM_THANH",
        unit_price=Decimal("620000.00"),
        stock_quantity=9,
        min_stock_threshold=4,
    ),
    SeedSparePartSpec(
        part_id="part-spk-xm13-op6-01",
        part_code="SPK-XM13P-OP6P-01",
        part_name="Cụm loa kép Stereo Xiaomi 13 Pro / Find X6 Pro",
        category="AM_THANH",
        unit_price=Decimal("510000.00"),
        stock_quantity=10,
        min_stock_threshold=4,
    ),
    SeedSparePartSpec(
        part_id="part-mic-sub-flex-01",
        part_code="MIC-SUB-FLEX-01",
        part_name="Cụm Micro phụ thu âm video & khử ồn chủ động đa dòng máy",
        category="AM_THANH",
        unit_price=Decimal("360000.00"),
        stock_quantity=0,
        min_stock_threshold=5,
    ),
)

# 88 ánh xạ bổ sung (+ 32 nền BE-017 = 120 ánh xạ N-M): bảo đảm 12/12 dòng máy đều phủ đủ 6 nhóm AI
FULL_SEED_EXTRA_COMPATIBILITIES: tuple[SeedCompatibilitySpec, ...] = (
    # PIN
    SeedCompatibilitySpec(
        "BAT-IP13P-01",
        "mdl-apple-ip13pro-128",
        "Đo áp cell >= 3.85V, sang mạch BMS gốc và reset chu kỳ pin trước khi ép ron.",
    ),
    SeedCompatibilitySpec(
        "BAT-IP14PM-01",
        "mdl-apple-ip14pm-256",
        "Kiểm tra tổng trở chân SWI và dòng sạc tối đa 27W chuẩn PD sau lắp đặt.",
    ),
    SeedCompatibilitySpec(
        "BAT-S24U-01",
        "mdl-samsung-s24u-256",
        "Hiện hết hàng (stock = 0) — báo quản lý nhập bổ sung pin EB-BS928ABY cho S24 Ultra.",
    ),
    SeedCompatibilitySpec(
        "BAT-S23U-01",
        "mdl-samsung-s24u-256",
        "Pin dự phòng test dòng 5000mAh dùng tạm đo kiểm mainboard S24 Ultra khi hết mã chính.",
    ),
    SeedCompatibilitySpec(
        "BAT-TABS9-01",
        "mdl-samsung-tabs9-128",
        "Tồn kho thấp (stock <= 4); đo dòng standby < 18mA trên mạch nguồn Tab S9 5G.",
    ),
    SeedCompatibilitySpec(
        "BAT-IPADPM2-01",
        "mdl-apple-ipadprom2-128",
        "Kiểm tra điện áp 2 cell cân bằng và test sạc USB-C 30W trước khi đóng màn hình.",
    ),
    SeedCompatibilitySpec(
        "BAT-XM13P-OP6P-01",
        "mdl-xiaomi-13pro-256",
        "Pin cell kép hỗ trợ HyperCharge 120W; đo cảm biến nhiệt NTC ~10k Ohm.",
    ),
    SeedCompatibilitySpec(
        "BAT-XM13P-OP6P-01",
        "mdl-oppo-findx6p-256",
        "Hỗ trợ SuperVOOC 100W; kiểm tra mạch bảo vệ quá dòng 2 chân B+/B- trước đóng lưng.",
    ),
    # MAN_HINH
    SeedCompatibilitySpec(
        "SCR-IP13P-01",
        "mdl-apple-ip13pro-128",
        "Sao chép True Tone từ màn cũ, test tần số quét 120Hz và lưới cảm ứng đa điểm.",
    ),
    SeedCompatibilitySpec(
        "SCR-IP14PM-01",
        "mdl-apple-ip14pm-256",
        "Tồn kho thấp (stock = 2); đo áp đường cấp màn hình 1.8V và sao chép True Tone.",
    ),
    SeedCompatibilitySpec(
        "SCR-S24U-01",
        "mdl-samsung-s24u-256",
        "Hiệu chuẩn vân tay siêu âm và kiểm tra độ sáng tối đa ngoài trời + S-Pen.",
    ),
    SeedCompatibilitySpec(
        "SCR-IPAD11-01",
        "mdl-apple-ipadair5-64",
        "Đo chạm áp đèn nền 20V trên main trước khi gắn socket màn hình Liquid Retina.",
    ),
    SeedCompatibilitySpec(
        "SCR-IPAD11-01",
        "mdl-apple-ipadprom2-128",
        "Hỗ trợ ProMotion 120Hz & Apple Pencil Hover; kiểm tra True Tone sau khi lắp.",
    ),
    SeedCompatibilitySpec(
        "SCR-TABS9-01",
        "mdl-samsung-tabs9-128",
        "Hiện hết hàng (stock = 0) — kiểm tra cáp hiển thị và báo quản lý đặt màn Tab S9.",
    ),
    SeedCompatibilitySpec(
        "SCR-S23U-01",
        "mdl-samsung-tabs9-128",
        "Panel OLED thử tín hiệu hiển thị tạm trên máy cấp nguồn khi chẩn đoán lỗi IC hình.",
    ),
    SeedCompatibilitySpec(
        "SCR-XM13P-OP6P-01",
        "mdl-xiaomi-13pro-256",
        "Hiệu chuẩn cảm biến vân tay quang học qua menu CIT và kiểm tra điểm chết nền xám.",
    ),
    SeedCompatibilitySpec(
        "SCR-XM13P-OP6P-01",
        "mdl-oppo-findx6p-256",
        "Test hiển thị 120Hz LTPO và kiểm tra độ đều sáng ở mức 10% độ sáng.",
    ),
    # CAMERA
    SeedCompatibilitySpec(
        "CAM-IP13P-01",
        "mdl-apple-ip13pro-128",
        "Test chống rung Sensor-Shift, ống kính Tele 3x và lấy nét cận cảnh Macro.",
    ),
    SeedCompatibilitySpec(
        "CAM-IP14PM-01",
        "mdl-apple-ip14pm-256",
        "Kiểm tra cảm biến 48MP ProRAW, đèn Flash và đồng bộ cảm biến LiDAR.",
    ),
    SeedCompatibilitySpec(
        "CAM-S24U-01",
        "mdl-samsung-s24u-256",
        "Hiện hết hàng (stock = 0) — kiểm tra áp 2.8V đường camera và đặt cụm 200MP mới.",
    ),
    SeedCompatibilitySpec(
        "CAM-S23U-01",
        "mdl-samsung-s24u-256",
        "Cụm camera chính OIS dự phòng test đường truyền MIPI khi cụm 200MP hết hàng.",
    ),
    SeedCompatibilitySpec(
        "CAM-TABLET-01",
        "mdl-apple-ipadair5-64",
        "Kiểm tra lấy nét tự động và độ sạch ống kính sau khi thay cụm camera iPad Air 5.",
    ),
    SeedCompatibilitySpec(
        "CAM-TABLET-01",
        "mdl-apple-ipadprom2-128",
        "Test đồng thời camera góc rộng, góc siêu rộng và cảm biến quét sâu LiDAR.",
    ),
    SeedCompatibilitySpec(
        "CAM-TABLET-01",
        "mdl-samsung-tabs9-128",
        "Đo áp cấp camera 1.8V/2.8V và test quay video 4K 30fps ổn định không giật khung.",
    ),
    SeedCompatibilitySpec(
        "CAM-FRONT-APPLE-01",
        "mdl-apple-ip13pro-128",
        "Lưu ý giữ nguyên cụm Flood Illuminator gốc để không mất FaceID khi thay cam trước.",
    ),
    SeedCompatibilitySpec(
        "CAM-FRONT-APPLE-01",
        "mdl-apple-ip14pro-256",
        "Test lấy nét tự động Autofocus trên camera selfie 12MP và FaceID dưới 1 giây.",
    ),
    SeedCompatibilitySpec(
        "CAM-FRONT-APPLE-01",
        "mdl-apple-ip14pm-256",
        "Kiểm tra cáp TrueDepth không gập gãy và căn chỉnh ron chống bụi Dynamic Island.",
    ),
    SeedCompatibilitySpec(
        "CAM-FRONT-APPLE-01",
        "mdl-apple-ip15pm-256",
        "Test camera selfie 4K HDR và đo tổng trở đường I2C cụm cảm biến trước.",
    ),
    SeedCompatibilitySpec(
        "CAM-LEICA-1IN-01",
        "mdl-xiaomi-13pro-256",
        "Tồn kho thấp (stock <= 4); kiểm tra ống kính Tele nổi Leica 75mm & OIS.",
    ),
    SeedCompatibilitySpec(
        "CAM-LEICA-1IN-01",
        "mdl-oppo-findx6p-256",
        "Kiểm tra cụm cảm biến 1-inch Hasselblad, lấy nét laser và chống rung 4K.",
    ),
    # IC_BO_MACH
    SeedCompatibilitySpec(
        "IC-TRISTAR-U2-02",
        "mdl-apple-ip13pro-128",
        "Thay khi ăn dòng chờ 0.08A-0.25A, báo phụ kiện không hỗ trợ hoặc không nhận USB.",
    ),
    SeedCompatibilitySpec(
        "IC-TRISTAR-U2-02",
        "mdl-apple-ip14pro-256",
        "Đo tổng trở 4 chân D+/D-/ACC1/ACC2 cổng sạc trước khi khò thay IC U2/Hydra.",
    ),
    SeedCompatibilitySpec(
        "IC-TRISTAR-U2-02",
        "mdl-apple-ip14pm-256",
        "Kiểm tra dòng sạc PD 20W/27W ổn định và dòng standby về 0.00A sau khi đóng IC.",
    ),
    SeedCompatibilitySpec(
        "IC-PMIC-338S-01",
        "mdl-apple-ip13pro-128",
        "Đo chạm đường PP_VDD_MAIN & PP_VDD_BOOST trước khi nhấc IC nguồn PMIC 338S.",
    ),
    SeedCompatibilitySpec(
        "IC-PMIC-338S-01",
        "mdl-apple-ip14pm-256",
        "Kiểm tra các đường áp Buck 0.8V/1.2V/1.8V khởi động nguồn không nóng bất thường.",
    ),
    SeedCompatibilitySpec(
        "IC-PMIC-338SM2-01",
        "mdl-apple-ip14pm-256",
        "Thay thế khi máy sập nguồn đột ngột hoặc mất áp LDO cấp cho khối hiển thị/camera.",
    ),
    SeedCompatibilitySpec(
        "IC-PMIC-338SM2-01",
        "mdl-apple-ip15pm-256",
        "Đo dòng khởi động 0.12A-0.38A; làm chân BGA ở 330°C tránh ảnh hưởng CPU A17.",
    ),
    SeedCompatibilitySpec(
        "IC-PMIC-338SM2-01",
        "mdl-apple-ipadprom2-128",
        "Đo chạm đường nguồn chính PPBUS_G3H và kiểm tra áp cấp cho chip M2.",
    ),
    SeedCompatibilitySpec(
        "IC-AUDIO-CS42L84-01",
        "mdl-apple-ip13pro-128",
        "Xử lý lỗi mất loa thoại, không ghi âm được micro hoặc treo táo do chạm đường I2S.",
    ),
    SeedCompatibilitySpec(
        "IC-AUDIO-CS42L84-01",
        "mdl-apple-ip14pro-256",
        "Đo tổng trở đường I2S & áp cấp 1.8V Audio Codec trước khi thay IC CS42L84.",
    ),
    SeedCompatibilitySpec(
        "IC-AUDIO-CS42L84-01",
        "mdl-apple-ip15pm-256",
        "Kiểm tra tín hiệu mic chống ồn và loa kép sau khi thay IC âm thanh.",
    ),
    SeedCompatibilitySpec(
        "IC-AUDIO-CS42L84-01",
        "mdl-apple-ipadprom2-128",
        "Kiểm tra 4 kênh khuếch đại loa Quad-Speaker và micro phòng thu trên main M2.",
    ),
    SeedCompatibilitySpec(
        "IC-WIFI-BCM4388-01",
        "mdl-apple-ip13pro-128",
        "Tồn kho thấp (stock = 2); mở khóa địa chỉ MAC Wi-Fi trước khi đóng IC BCM4388.",
    ),
    SeedCompatibilitySpec(
        "IC-WIFI-BCM4388-01",
        "mdl-apple-ip14pm-256",
        "Xử lý lỗi mờ nút bật Wi-Fi/Bluetooth hoặc sóng Wi-Fi yếu bất thường.",
    ),
    SeedCompatibilitySpec(
        "IC-WIFI-BCM4388-01",
        "mdl-apple-ipadair5-64",
        "Kiểm tra áp cấp 3.3V khối Wi-Fi 6E và sóng ăng-ten 5GHz sau sửa chữa.",
    ),
    SeedCompatibilitySpec(
        "IC-WIFI-BCM4388-01",
        "mdl-apple-ipadprom2-128",
        "Tồn kho thấp (stock = 2); đo đường PCIe nối giữa M2 và mô-đun Wi-Fi 6E.",
    ),
    SeedCompatibilitySpec(
        "IC-BB-SDX70-01",
        "mdl-samsung-s24u-256",
        "Hiện hết hàng (stock = 0) — thay khi mất IMEI, không có dịch vụ SIM hoặc rớt 5G.",
    ),
    SeedCompatibilitySpec(
        "IC-BB-SDX70-01",
        "mdl-samsung-tabs9-128",
        "Hiện hết hàng (stock = 0) — đo áp RF 1.8V và khay SIM 5G trước khi đặt IC X70.",
    ),
    SeedCompatibilitySpec(
        "IC-BB-SDX70-01",
        "mdl-xiaomi-13pro-256",
        "Hiện hết hàng (stock = 0) — kiểm tra khối trung tần RF & sóng 4G/5G.",
    ),
    SeedCompatibilitySpec(
        "IC-BB-SDX70-01",
        "mdl-oppo-findx6p-256",
        "Hiện hết hàng (stock = 0) — thay khi mất sóng 5G sau va đập mạnh.",
    ),
    SeedCompatibilitySpec(
        "IC-PMIC-S2MPS26-01",
        "mdl-samsung-s24u-256",
        "Đo chạm đường VPH_PWR và áp cấp sạc nhanh 45W trước khi thay IC PMIC S2MPS26.",
    ),
    SeedCompatibilitySpec(
        "IC-PMIC-S2MPS26-01",
        "mdl-samsung-tabs9-128",
        "Kiểm tra dòng sạc 45W và dòng nguồn khởi động CPU Snapdragon 8 Gen 2 for Galaxy.",
    ),
    SeedCompatibilitySpec(
        "IC-PMIC-PM8550-01",
        "mdl-xiaomi-13pro-256",
        "Hiện hết hàng (stock = 0) — thay khi sập nguồn nóng IC nguồn PM8550.",
    ),
    SeedCompatibilitySpec(
        "IC-PMIC-PM8550-01",
        "mdl-oppo-findx6p-256",
        "Hiện hết hàng (stock = 0) — đo tổng trở các cuộn dây Buck xung quanh PM8550.",
    ),
    SeedCompatibilitySpec(
        "IC-BB-SDR735-01",
        "mdl-xiaomi-13pro-256",
        "Thay khi sóng di động chập chờn hoặc mất băng tần 5G NR sau rơi rớt.",
    ),
    SeedCompatibilitySpec(
        "IC-BB-SDR735-01",
        "mdl-oppo-findx6p-256",
        "Đo áp 1.2V/1.8V khối RF và kiểm tra lại độ ổn định cuộc gọi VoLTE.",
    ),
    SeedCompatibilitySpec(
        "IC-DISP-TPS65651-01",
        "mdl-samsung-s24u-256",
        "Đo áp ELVDD (+4.6V) và ELVSS (-4.4V) cấp màn hình AMOLED khi mất hiển thị.",
    ),
    SeedCompatibilitySpec(
        "IC-DISP-TPS65651-01",
        "mdl-samsung-tabs9-128",
        "Xử lý lỗi đen màn hình còn rung/chuông do mất áp cấp panel OLED.",
    ),
    SeedCompatibilitySpec(
        "IC-DISP-TPS65651-01",
        "mdl-xiaomi-13pro-256",
        "Kiểm tra cuộn dây boost áp hiển thị và tụ lọc đầu ra quanh IC TPS65651.",
    ),
    SeedCompatibilitySpec(
        "IC-DISP-TPS65651-01",
        "mdl-oppo-findx6p-256",
        "Đo tổng trở chân socket màn hình trước khi thay IC cấp áp hiển thị.",
    ),
    # CONG_SAC
    SeedCompatibilitySpec(
        "CHG-IP13P-14PM-01",
        "mdl-apple-ip13pro-128",
        "Kiểm tra sạc nhanh PD 20W, đồng bộ dữ liệu USB và micro đàm thoại dưới.",
    ),
    SeedCompatibilitySpec(
        "CHG-IP13P-14PM-01",
        "mdl-apple-ip14pm-256",
        "Kiểm tra chống khởi động lại 3 phút (cảm biến áp suất trên cụm cáp sạc).",
    ),
    SeedCompatibilitySpec(
        "CHG-S24U-TABS9-01",
        "mdl-samsung-s24u-256",
        "Test sạc nhanh 45W, truyền dữ liệu DeX USB-C và không báo cảnh báo độ ẩm.",
    ),
    SeedCompatibilitySpec(
        "CHG-S24U-TABS9-01",
        "mdl-samsung-tabs9-128",
        "Kiểm tra sạc nhanh 45W, xuất hình ảnh HDMI qua USB-C và nhận thẻ SIM 5G.",
    ),
    SeedCompatibilitySpec(
        "CHG-IPADPM2-01",
        "mdl-apple-ipadprom2-128",
        "Hiện hết hàng (stock = 0) — đo chân CC1/CC2 Thunderbolt và báo quản lý nhập cáp.",
    ),
    SeedCompatibilitySpec(
        "CHG-IP15PM-01",
        "mdl-apple-ipadprom2-128",
        "Cụm USB-C dự phòng kiểm tra dòng nạp 20W/30W khi cổng Thunderbolt 4 tạm hết.",
    ),
    SeedCompatibilitySpec(
        "CHG-XM13P-OP6P-01",
        "mdl-xiaomi-13pro-256",
        "Test nhận HyperCharge 120W ổn định không tụt dòng và mic thoại chân sạc.",
    ),
    SeedCompatibilitySpec(
        "CHG-XM13P-OP6P-01",
        "mdl-oppo-findx6p-256",
        "Kiểm tra nhận SuperVOOC 100W và nhận kết nối dữ liệu máy tính USB.",
    ),
    SeedCompatibilitySpec(
        "CHG-MAGSAFE-COIL-01",
        "mdl-apple-ip14pro-256",
        "Tồn kho thấp (stock = 3); test sạc không dây MagSafe 15W và đọc thẻ NFC.",
    ),
    SeedCompatibilitySpec(
        "CHG-MAGSAFE-COIL-01",
        "mdl-apple-ip14pm-256",
        "Kiểm tra nhiệt độ mặt lưng < 41°C khi sạc không dây liên tục 15 phút.",
    ),
    SeedCompatibilitySpec(
        "CHG-MAGSAFE-COIL-01",
        "mdl-apple-ip15pm-256",
        "Test đồng bộ NFC Apple Pay và sạc không dây chuẩn Qi2 15W.",
    ),
    SeedCompatibilitySpec(
        "CHG-MAGSAFE-COIL-01",
        "mdl-samsung-s24u-256",
        "Test sạc không dây 15W, chia sẻ pin ngược Wireless PowerShare và NFC.",
    ),
    # AM_THANH
    SeedCompatibilitySpec(
        "SPK-EAR-APPLE-01",
        "mdl-apple-ip13pro-128",
        "Kiểm tra loa thoại trong rõ nét và cảm biến tiệm cận tắt màn khi nghe gọi.",
    ),
    SeedCompatibilitySpec(
        "SPK-EAR-APPLE-01",
        "mdl-apple-ip14pro-256",
        "Test âm thanh loa trên cân bằng stereo với loa đáy ở mức 100% âm lượng.",
    ),
    SeedCompatibilitySpec(
        "SPK-EAR-APPLE-01",
        "mdl-apple-ip14pm-256",
        "Kiểm tra độ trong thoại và lưới lọc bụi loa thoại trên Dynamic Island.",
    ),
    SeedCompatibilitySpec(
        "SPK-EAR-APPLE-01",
        "mdl-apple-ip15pm-256",
        "Kiểm tra trở kháng loa thoại và độ nhạy cảm biến ánh sáng tự động.",
    ),
    SeedCompatibilitySpec(
        "SPK-BOT-IP14PM-01",
        "mdl-apple-ip13pro-128",
        "Test phát dải trầm 100Hz-10kHz không rè màng loa, dán lại zoăng chống bụi.",
    ),
    SeedCompatibilitySpec(
        "SPK-BOT-IP14PM-01",
        "mdl-apple-ip14pm-256",
        "Kiểm tra độ kín khoang cộng hưởng loa ngoài dưới và độ lớn âm lượng tối đa.",
    ),
    SeedCompatibilitySpec(
        "SPK-QUAD-IPAD-01",
        "mdl-apple-ipadair5-64",
        "Tồn kho thấp (stock = 2); test loa stereo ngang/dọc trên iPad Air 5.",
    ),
    SeedCompatibilitySpec(
        "SPK-QUAD-IPAD-01",
        "mdl-apple-ipadprom2-128",
        "Tồn kho thấp (stock = 2); kiểm tra cân bằng âm lượng cả 4 củ loa Quad-Speaker.",
    ),
    SeedCompatibilitySpec(
        "SPK-S24U-TABS9-01",
        "mdl-samsung-s24u-256",
        "Test loa Dolby Atmos ở âm lượng 100% và mic chống ồn khi quay video.",
    ),
    SeedCompatibilitySpec(
        "SPK-S24U-TABS9-01",
        "mdl-samsung-tabs9-128",
        "Kiểm tra bộ loa AKG đa kênh và độ rõ micro học trực tuyến.",
    ),
    SeedCompatibilitySpec(
        "SPK-XM13P-OP6P-01",
        "mdl-xiaomi-13pro-256",
        "Kiểm tra âm lượng loa kép không rè và độ nhạy micro ghi âm.",
    ),
    SeedCompatibilitySpec(
        "SPK-XM13P-OP6P-01",
        "mdl-oppo-findx6p-256",
        "Test loa kép Dolby Atmos và trở kháng màng loa (~8 Ohm).",
    ),
    SeedCompatibilitySpec(
        "MIC-SUB-FLEX-01",
        "mdl-apple-ip14pro-256",
        "Hiện hết hàng (stock = 0) — thay khi quay video mất tiếng hoặc chống ồn kém.",
    ),
    SeedCompatibilitySpec(
        "MIC-SUB-FLEX-01",
        "mdl-samsung-s23u-256",
        "Hiện hết hàng (stock = 0) — kiểm tra tổng trở đường mic trên trước khi đặt hàng.",
    ),
    SeedCompatibilitySpec(
        "MIC-SUB-FLEX-01",
        "mdl-xiaomi-14-256",
        "Hiện hết hàng (stock = 0) — xử lý lỗi ghi âm nhỏ tiếng hoặc rè khi bật loa ngoài.",
    ),
    SeedCompatibilitySpec(
        "MIC-SUB-FLEX-01",
        "mdl-oppo-findx6p-256",
        "Hiện hết hàng (stock = 0) — báo quản lý nhập cụm mic phụ thu âm video.",
    ),
)

# ---------------------------------------------------------------------------
# 2. Danh mục tên/địa chỉ khách hàng & màu sắc thương mại tiếng Việt
# ---------------------------------------------------------------------------

_SURNAMES = (
    "Nguyễn",
    "Trần",
    "Lê",
    "Phạm",
    "Hoàng",
    "Huỳnh",
    "Phan",
    "Vũ",
    "Võ",
    "Đặng",
    "Bùi",
    "Đỗ",
    "Hồ",
    "Ngô",
    "Dương",
    "Lý",
)
_MIDDLE_NAMES = (
    "Minh",
    "Thị Ngọc",
    "Hoàng",
    "Khánh",
    "Đức",
    "Thu",
    "Quang",
    "Hải",
    "Tuấn",
    "Phương",
    "Thành",
    "Gia",
    "Thanh",
)
_GIVEN_NAMES = (
    "Quân",
    "Lan",
    "Nam",
    "Linh",
    "Thịnh",
    "Trang",
    "Huy",
    "Yến",
    "Kiệt",
    "Thảo",
    "Đạt",
    "Mai",
    "Tùng",
    "Vy",
    "Long",
    "Nhi",
    "Khoa",
    "Anh",
    "Phúc",
)
_STREETS = (
    "Trần Duy Hưng, Cầu Giấy, Hà Nội",
    "Thái Hà, Đống Đa, Hà Nội",
    "Xã Đàn, Đống Đa, Hà Nội",
    "Xuân Thủy, Cầu Giấy, Hà Nội",
    "Nguyễn Chí Thanh, Ba Đình, Hà Nội",
    "Láng Hạ, Đống Đa, Hà Nội",
    "Nguyễn Trãi, Thanh Xuân, Hà Nội",
    "Minh Khai, Hai Bà Trưng, Hà Nội",
    "Lê Văn Lương, Thanh Xuân, Hà Nội",
    "Cách Mạng Tháng 8, Quận 3, TP.HCM",
    "Nguyễn Thị Minh Khai, Quận 1, TP.HCM",
    "Phan Xích Long, Phú Nhuận, TP.HCM",
)
_COLORS_BY_BRAND: dict[str, tuple[str, ...]] = {
    "Apple": ("Đen không gian", "Tím đậm", "Titan tự nhiên", "Titan xanh", "Bạc", "Ánh sao"),
    "Samsung": ("Đen Phantom", "Kem", "Xanh Botanic", "Xám Titan", "Tím Titan"),
    "Xiaomi": ("Đen mờ", "Trắng ngọc", "Xanh ngọc bích"),
    "OPPO": ("Đen gốm", "Xanh rêu", "Nâu da sa mạc"),
}
_ACCESSORIES_SAMPLES = (
    "Thân máy trần",
    "Hộp gốc, cáp sạc chính hãng",
    "Thân máy trần, ốp bảo vệ",
    "Kèm cáp sạc nhanh và củ sạc",
)
_WARRANTY_ISSUES = (
    "Loa ngoài bị rè khi mở âm lượng trên 80% trong lúc nghe gọi hoặc phát nhạc",
    "Pin tụt nhanh bất thường từ 30% xuống sập nguồn khi dùng mạng 5G",
    "Cổng sạc USB-C chập chờn, cần lắc nhẹ đầu cáp mới nhận sạc nhanh",
    "Cảm ứng vùng mép phải thỉnh thoảng phản hồi chậm sau khi cập nhật phần mềm",
    "Camera sau lấy nét chậm và có tiếng rung nhẹ khi chuyển sang ống kính Tele",
    "Micro đàm thoại nhỏ tiếng khi khách hàng gọi thoại trong môi trường ngoài trời",
    "Sóng di động 5G thỉnh thoảng rớt về 4G khi di chuyển trong tòa nhà",
    "Màn hình xuất hiện vệt ám nhẹ ở thanh điều hướng khi để nền trắng tối đa",
    "Nút tăng giảm âm lượng bấm nặng tay hơn bình thường ở góc trên",
    "Sạc không dây nóng máy và tự ngắt sau khoảng 10 phút đặt trên đế sạc",
)
_WARRANTY_COMPLETED_NOTES = (
    "Đã kiểm tra đo dòng, vệ sinh tiếp xúc và thay mới cụm linh kiện bảo hành chính hãng; "
    "test toàn bộ chức năng ổn định 100% trước khi bàn giao lại cho khách hàng.",
    "Đã thay thế linh kiện mới đạt chuẩn kỹ thuật, kiểm thử liên tục 2 giờ (sạc, nhiệt độ, "
    "âm thanh, sóng di động) không còn tái phát lỗi.",
    "Đã hiệu chuẩn lại phần cứng và cập nhật firmware ổn định; kiểm tra tổng thể đạt tiêu "
    "chuẩn xuất xưởng trước khi đóng phiếu trả máy.",
)
_WARRANTY_REJECTED_NOTES = (
    "Từ chối bảo hành miễn phí: phát hiện dấu hiệu nứt vỡ kính góc dưới và cấn móp khung "
    "do tác động rơi vỡ mạnh từ người sử dụng (tư vấn chuyển sửa chữa dịch vụ).",
    "Từ chối bảo hành miễn phí: giấy quỳ bên trong khay SIM đã chuyển đỏ, có dấu hiệu oxy "
    "hóa do thiết bị vào nước ngoài phạm vi bảo hành tiêu chuẩn.",
    "Từ chối bảo hành miễn phí: tem niêm phong ốc đáy bị rách, phát hiện dấu hiệu tự ý "
    "tháo mở phần cứng tại đơn vị bên ngoài trong thời gian bảo hành.",
)

_ANGLE_PALETTE: dict[ImageType, tuple[tuple[int, int, int], tuple[int, int, int], str]] = {
    ImageType.FRONT: ((15, 23, 42), (15, 118, 110), "MAT TRUOC"),
    ImageType.BACK: ((30, 41, 59), (2, 132, 199), "MAT SAU"),
    ImageType.LEFT_EDGE: ((51, 65, 85), (13, 148, 136), "CANH TRAI"),
    ImageType.RIGHT_EDGE: ((71, 85, 105), (5, 150, 105), "CANH PHAI"),
    ImageType.INSPECTION_DEFECT: ((69, 26, 3), (217, 119, 6), "ANH LOI BM-02"),
    ImageType.WARRANTY_INTAKE: ((30, 27, 75), (79, 70, 229), "TIEP NHAN BH"),
}


# ---------------------------------------------------------------------------
# 3. Kiểu dữ liệu tóm tắt kết quả seed
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class FullSeedSummary:
    """Thống kê số bản ghi của toàn bộ 14 bảng sau khi chạy seed_sample_data."""

    users_total: int
    customers_total: int
    device_models_total: int
    devices_total: int
    device_images_total: int
    inspection_criteria_total: int
    inspection_records_total: int
    inspection_details_total: int
    spare_parts_total: int
    part_compatibilities_total: int
    replacement_history_total: int
    sales_invoices_total: int
    warranty_tickets_total: int
    audit_logs_total: int
    devices_created_now: int
    devices_skipped_now: int

    def as_table_counts(self) -> dict[str, int]:
        return {
            "users": self.users_total,
            "customers": self.customers_total,
            "device_models": self.device_models_total,
            "devices": self.devices_total,
            "device_images": self.device_images_total,
            "inspection_criteria": self.inspection_criteria_total,
            "inspection_records": self.inspection_records_total,
            "inspection_details": self.inspection_details_total,
            "spare_parts": self.spare_parts_total,
            "part_compatibilities": self.part_compatibilities_total,
            "replacement_history": self.replacement_history_total,
            "sales_invoices": self.sales_invoices_total,
            "warranty_tickets": self.warranty_tickets_total,
            "audit_logs": self.audit_logs_total,
        }


# ---------------------------------------------------------------------------
# 4. Tiện ích sinh ID, ảnh PNG & cấu hình lỗi BM-02 chuẩn BR-03
# ---------------------------------------------------------------------------


def _sid(key: str) -> str:
    return str(uuid5(_SAMPLE_NS, key))


def _qr_token(key: str) -> str:
    part1 = uuid5(_SAMPLE_NS, f"qr-a:{key}").hex
    part2 = uuid5(_SAMPLE_NS, f"qr-b:{key}").hex
    return f"{part1}{part2}"


def _ensure_seed_asset_image(
    upload_root: Path,
    model_id: str,
    model_label: str,
    img_type: ImageType,
) -> str:
    """Sinh tối giản 1 file PNG tái sử dụng theo (model_id, image_type) để UI luôn tải 200 OK."""
    asset_dir = upload_root / "seed_assets" / model_id
    asset_dir.mkdir(parents=True, exist_ok=True)
    filename = f"{img_type.value.lower()}.png"
    file_path = asset_dir / filename
    if not file_path.exists():
        bg, accent, label = _ANGLE_PALETTE[img_type]
        img = Image.new("RGB", (480, 360), color=bg)
        draw = ImageDraw.Draw(img)
        draw.rounded_rectangle([24, 24, 456, 336], radius=18, outline=accent, width=4)
        draw.rounded_rectangle(
            [156, 62, 324, 298],
            radius=22,
            fill=(248, 250, 252),
            outline=accent,
            width=3,
        )
        draw.text((178, 158), label, fill=(15, 23, 42))
        draw.text((168, 188), model_label[:22], fill=(71, 85, 105))
        img.save(file_path, format="PNG", optimize=True)
    return f"/uploads/seed_assets/{model_id}/{filename}"


def _round_retail_price(suggested: Decimal, grade: OverallGrade) -> Decimal:
    """Tính giá bán lẻ niêm yết hợp lý cao hơn giá thu mua đề xuất (làm tròn bậc 10.000đ)."""
    markup_map = {
        OverallGrade.A: Decimal("1.13"),
        OverallGrade.B: Decimal("1.15"),
        OverallGrade.C: Decimal("1.18"),
    }
    factor = markup_map.get(grade, Decimal("1.14"))
    raw = max(Decimal("1500000.00"), suggested * factor)
    ten_k = Decimal("10000")
    rounded_ten_k = (raw / ten_k).quantize(Decimal("1"), rounding=ROUND_HALF_UP) * ten_k
    return rounded_ten_k.quantize(_TWO_PLACES, rounding=ROUND_HALF_UP)


def _clamp_deduction(rule: CriterionRuleBound, desired: int) -> int:
    return max(rule.min_deduction, min(rule.max_deduction, desired))


# ---------------------------------------------------------------------------
# 5. Upsert các bảng danh mục mở rộng (Users, Models, SpareParts, Compat, Customers)
# ---------------------------------------------------------------------------


def _upsert_extra_users(session: Session) -> dict[str, User]:
    existing_by_username = {
        u.username: u for u in session.scalars(select(User)).all()
    }
    cached_staff_hash: str | None = None
    for spec in EXTRA_STAFF_USERS:
        existing = existing_by_username.get(spec.username)
        if existing is None:
            if cached_staff_hash is None:
                cached_staff_hash = hash_password(spec.plain_password)
            user = User(
                user_id=spec.user_id,
                username=spec.username,
                password_hash=cached_staff_hash,
                full_name=spec.full_name,
                role=spec.role.value,
                is_active=spec.is_active,
            )
            session.add(user)
            existing_by_username[spec.username] = user
    session.flush()
    return existing_by_username


def _upsert_extra_device_models(session: Session) -> dict[str, DeviceModel]:
    existing_models = list(session.scalars(select(DeviceModel)).all())
    by_id = {m.model_id: m for m in existing_models}
    by_key = {(m.brand, m.model_name, m.storage_capacity): m for m in existing_models}

    for spec in FULL_SEED_EXTRA_MODELS:
        key = (spec.brand, spec.model_name, spec.storage_capacity)
        existing = by_id.get(spec.model_id) or by_key.get(key)
        if existing is None:
            model = DeviceModel(
                model_id=spec.model_id,
                device_type=spec.device_type.value,
                brand=spec.brand,
                model_name=spec.model_name,
                storage_capacity=spec.storage_capacity,
                base_market_price=spec.base_market_price,
            )
            session.add(model)
            by_id[model.model_id] = model
            by_key[key] = model
        else:
            existing.device_type = spec.device_type.value
            existing.base_market_price = spec.base_market_price
            by_id[existing.model_id] = existing

    session.flush()
    return by_id


def _upsert_extra_spare_parts_and_compatibilities(
    session: Session,
    models_by_id: dict[str, DeviceModel],
) -> tuple[dict[str, SparePart], dict[tuple[str, str], list[SparePart]]]:
    parts_by_code = {p.part_code: p for p in session.scalars(select(SparePart)).all()}
    for spec in FULL_SEED_EXTRA_PARTS:
        existing = parts_by_code.get(spec.part_code)
        if existing is None:
            part = SparePart(
                part_id=spec.part_id,
                part_code=spec.part_code,
                part_name=spec.part_name,
                category=spec.category,
                unit_price=spec.unit_price,
                stock_quantity=spec.stock_quantity,
                min_stock_threshold=spec.min_stock_threshold,
            )
            session.add(part)
            parts_by_code[spec.part_code] = part
        else:
            existing.part_name = spec.part_name
            existing.category = spec.category
            existing.unit_price = spec.unit_price
            existing.min_stock_threshold = spec.min_stock_threshold
    session.flush()

    existing_compats = {
        (c.part_id, c.model_id): c
        for c in session.scalars(select(PartCompatibility)).all()
    }
    for spec in FULL_SEED_EXTRA_COMPATIBILITIES:
        part = parts_by_code.get(spec.part_code)
        if part is None:
            raise ValueError(f"Thiếu linh kiện part_code={spec.part_code}")
        if spec.model_id not in models_by_id:
            raise ValueError(f"Thiếu dòng máy model_id={spec.model_id}")
        pair = (part.part_id, spec.model_id)
        existing_c = existing_compats.get(pair)
        if existing_c is None:
            compat = PartCompatibility(
                compatibility_id=_sid(f"compat:{part.part_id}:{spec.model_id}"),
                part_id=part.part_id,
                model_id=spec.model_id,
                technical_note=spec.technical_note,
            )
            session.add(compat)
            existing_compats[pair] = compat
        else:
            existing_c.technical_note = spec.technical_note
    session.flush()

    # Dựng bản đồ (model_id, category) -> list[SparePart] ưu tiên stock_quantity > 0 lên đầu
    parts_by_id = {p.part_id: p for p in parts_by_code.values()}
    compat_map: dict[tuple[str, str], list[SparePart]] = {}
    for (part_id, model_id) in existing_compats:
        part = parts_by_id.get(part_id)
        if part is None:
            continue
        compat_map.setdefault((model_id, part.category), []).append(part)

    for key in compat_map:
        compat_map[key].sort(
            key=lambda p: (p.stock_quantity > 0, p.stock_quantity, p.part_code),
            reverse=True,
        )

    for model_id in FULL_SEED_MODEL_IDS:
        for category in REQUIRED_AI_PART_CATEGORIES:
            if not compat_map.get((model_id, category)):
                raise ValueError(
                    f"Thiếu ánh xạ tương thích AI cho model_id={model_id}, category={category}"
                )

    return parts_by_code, compat_map


def _upsert_sample_customers(session: Session) -> tuple[list[Customer], list[Customer]]:
    """Tạo 65 khách hàng mẫu idempotent: 30 SELLER, 25 BUYER, 10 BOTH."""
    existing_by_id = {
        c.customer_id: c
        for c in session.scalars(select(Customer)).all()
    }
    sellers: list[Customer] = []
    buyers: list[Customer] = []

    for idx in range(1, 66):
        cid = _sid(f"customer:{idx:03d}")
        if idx <= 30:
            ctype = CustomerType.SELLER
        elif idx <= 55:
            ctype = CustomerType.BUYER
        else:
            ctype = CustomerType.BOTH

        customer = existing_by_id.get(cid)
        if customer is None:
            full_name = (
                f"{_SURNAMES[(idx * 3) % len(_SURNAMES)]} "
                f"{_MIDDLE_NAMES[(idx * 5) % len(_MIDDLE_NAMES)]} "
                f"{_GIVEN_NAMES[(idx * 7) % len(_GIVEN_NAMES)]}"
            )
            phone_prefix = ("090", "091", "098", "097", "093", "035")[idx % 6]
            phone_number = f"{phone_prefix}{4100000 + idx * 137:07d}"
            cccd_number = f"0010{90 + (idx % 10):02d}{200000 + idx * 97:06d}"
            address = f"{12 + (idx * 3) % 240} {_STREETS[idx % len(_STREETS)]}"
            customer = Customer(
                customer_id=cid,
                full_name=full_name,
                phone_number=phone_number,
                cccd_number=cccd_number,
                customer_type=ctype.value,
                address=address,
            )
            session.add(customer)
            existing_by_id[cid] = customer

        if ctype in (CustomerType.SELLER, CustomerType.BOTH):
            sellers.append(customer)
        if ctype in (CustomerType.BUYER, CustomerType.BOTH):
            buyers.append(customer)

    session.flush()
    return sellers, buyers


# ---------------------------------------------------------------------------
# 6. Kế hoạch 120 thiết bị đủ 9 trạng thái & cấu hình kịch bản BM-02
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class _DevicePlan:
    seq: int  # 1..120
    receipt_code: str
    imei_1: str
    imei_2: str | None
    model_id: str
    status: DeviceStatus
    missing_two_angles: bool
    profile: str
    extra_prelim_records: int  # 0, 1 hoặc 2 phiếu kiểm định trước phiếu chính thức
    refurbish_done: bool  # True nếu đã có replaced_by trên replacement_history
    seller_rejected_gate2: bool
    days_ago_created: int
    warranty_mode: str | None  # None, "OPEN_RECEIVED_UNASSIGNED", "OPEN_RECEIVED_ASSIGNED", ...
    closed_warranty_count: int  # 0, 1, 2 (cho máy SOLD)


def _build_120_device_plans() -> list[_DevicePlan]:
    """Dựng đúng 120 thiết bị phủ đủ 9 trạng thái BR-02, 3 cặp re-intake BR-01 & >=200 phiếu."""
    # Tổng 120 máy:
    # 1..10   PENDING_INSPECTION (10: 8 đủ 4 ảnh, 2 thiếu 2 ảnh)
    # 11..18  INSPECTING         (8: chưa nộp phiếu -> sẵn sàng Android + Admin release)
    # 19..28  WAITING_APPROVAL   (10: 5 không cần thay LK, 5 có FAIL_REPLACE chờ Cổng 3)
    # 29..36  REFURBISHING       (8: 4 chưa lắp xong replaced_by=NULL, 4 đã lắp xong chờ khóa)
    # 37..44  LOCKED             (8: đủ hạng A/B/C, qr_code 64 hex)
    # 45..56  READY_FOR_SALE     (12: đủ hạng A/B/C, sẵn sàng bán)
    # 57..98  SOLD               (42: 42 hóa đơn, 48 phiếu BH đã đóng, 6 máy đã hết hạn BH)
    # 99..110 IN_WARRANTY        (12: 12 hóa đơn còn hạn + 12 phiếu BH mở)
    # 111..120 RETURNED_TO_SELLER (10: 6 REJECTED Cổng 1 + 4 Seller từ chối Cổng 2)
    # Tổng phiếu kiểm định: 102 máy * 2 + 16 máy có phiếu phụ = 220 phiếu!
    # Tổng hóa đơn: 42 + 12 = 54 hóa đơn (>= 50)!
    # Tổng phiếu BH: 12 mở + 48 đóng = 60 phiếu (>= 50)!

    # 3 cặp re-intake BR-01 (lượt cũ đã SOLD / RETURNED_TO_SELLER, lượt mới dùng cùng imei_1)
    reintake_imeis = {
        5: "359200000900001",    # PENDING_INSPECTION (lượt 2 của máy #91 đã SOLD)
        91: "359200000900001",   # SOLD (lượt 1)
        21: "359200000900002",   # WAITING_APPROVAL (lượt 2 của máy #112 đã RETURNED)
        112: "359200000900002",  # RETURNED_TO_SELLER (lượt 1)
        48: "359200000900003",   # READY_FOR_SALE (lượt 2 của máy #95 đã SOLD)
        95: "359200000900003",   # SOLD (lượt 1)
    }

    plans: list[_DevicePlan] = []
    for seq in range(1, 121):
        receipt_code = f"REC-SEED-{seq:04d}"
        imei_1 = reintake_imeis.get(seq, f"359200001{seq:06d}")
        imei_2 = f"359200002{seq:06d}" if seq % 3 != 0 else None
        model_id = FULL_SEED_MODEL_IDS[(seq - 1) % len(FULL_SEED_MODEL_IDS)]

        missing_two_angles = False
        extra_prelim = 1
        refurbish_done = False
        seller_rejected = False
        warranty_mode: str | None = None
        closed_warranty_count = 0

        if seq <= 10:
            status = DeviceStatus.PENDING_INSPECTION
            missing_two_angles = seq in (9, 10)
            profile = "NONE"
            extra_prelim = 0
            days_ago = seq
        elif seq <= 18:
            status = DeviceStatus.INSPECTING
            profile = "NONE"
            extra_prelim = 0
            days_ago = seq - 6
        elif seq <= 28:
            status = DeviceStatus.WAITING_APPROVAL
            if seq <= 23:
                profile = ("GRADE_A_CLEAN", "GRADE_B_CLEAN", "GRADE_C_CLEAN")[(seq - 19) % 3]
            else:
                profile = (
                    "REPLACE_PIN_B",
                    "REPLACE_CHARGE_B",
                    "REPLACE_AUDIO_B",
                    "REPLACE_SCREEN_C",
                    "REPLACE_CAMERA_C",
                )[seq - 24]
            days_ago = 4 + (seq - 19)
        elif seq <= 36:
            status = DeviceStatus.REFURBISHING
            profile = (
                "REPLACE_PIN_B",
                "REPLACE_CHARGE_B",
                "REPLACE_SCREEN_C",
                "REPLACE_CAMERA_C",
            )[(seq - 29) % 4]
            refurbish_done = seq >= 33  # 29..32 chờ lắp (replaced_by=NULL), 33..36 đã lắp xong
            days_ago = 6 + (seq - 29)
        elif seq <= 44:
            status = DeviceStatus.LOCKED
            profile = (
                "GRADE_A_CLEAN",
                "REPLACE_PIN_B",
                "GRADE_B_CLEAN",
                "REPLACE_SCREEN_C",
                "GRADE_A_CLEAN",
                "REPLACE_AUDIO_B",
                "REPLACE_CAMERA_C",
                "GRADE_C_CLEAN",
            )[seq - 37]
            refurbish_done = True
            days_ago = 8 + (seq - 37)
        elif seq <= 56:
            status = DeviceStatus.READY_FOR_SALE
            profile = (
                "GRADE_A_CLEAN",
                "GRADE_A_CLEAN",
                "REPLACE_PIN_B",
                "GRADE_B_CLEAN",
                "REPLACE_CHARGE_B",
                "REPLACE_SCREEN_C",
                "REPLACE_CAMERA_C",
                "GRADE_C_CLEAN",
                "REPLACE_AUDIO_B",
                "GRADE_A_CLEAN",
                "REPLACE_PIN_B",
                "GRADE_B_CLEAN",
            )[seq - 45]
            refurbish_done = True
            days_ago = 10 + (seq - 45)
        elif seq <= 98:
            status = DeviceStatus.SOLD
            idx_sold = seq - 57  # 0..41
            # 6 máy cuối (seq 93..98): Hạng C (BH 3 tháng), bán 115..145 ngày trước -> hết hạn BH
            if idx_sold >= 36:
                profile = "REPLACE_SCREEN_C" if idx_sold % 2 == 0 else "GRADE_C_CLEAN"
                days_ago = 115 + (idx_sold - 36) * 5
            else:
                profile = (
                    "GRADE_A_CLEAN",
                    "GRADE_A_CLEAN",
                    "REPLACE_PIN_B",
                    "GRADE_B_CLEAN",
                    "REPLACE_CHARGE_B",
                    "REPLACE_AUDIO_B",
                    "REPLACE_SCREEN_C",
                    "REPLACE_CAMERA_C",
                    "GRADE_C_CLEAN",
                )[idx_sold % 9]
                # Rải đều trong 5..140 ngày để biểu đồ doanh thu ngày & tháng đều sinh động
                days_ago = 6 + (idx_sold * 3) + (idx_sold % 4)
            refurbish_done = True
            # 16 máy SOLD có 2 phiếu sơ bộ trước phiếu chính thức -> tổng phiếu = 220 (>= 200)
            if idx_sold < 16:
                extra_prelim = 2
            # 48 phiếu bảo hành đã đóng phân bổ cho 42 máy SOLD:
            # idx 0..5: 2 phiếu đã đóng mỗi máy (12 phiếu)
            # idx 6..41: 1 phiếu đã đóng mỗi máy (36 phiếu) -> 12 + 36 = 48 phiếu đóng!
            closed_warranty_count = 2 if idx_sold < 6 else 1
        elif seq <= 110:
            status = DeviceStatus.IN_WARRANTY
            idx_war = seq - 99  # 0..11
            profile = (
                "GRADE_A_CLEAN",
                "REPLACE_PIN_B",
                "GRADE_B_CLEAN",
                "REPLACE_CHARGE_B",
                "REPLACE_CAMERA_C",
                "GRADE_C_CLEAN",
            )[idx_war % 6]
            refurbish_done = True
            days_ago = 12 + idx_war * 4  # bán trong vòng 12..56 ngày -> luôn còn hạn bảo hành!
            # 4 RECEIVED (2 chưa gán KTV, 2 đã gán), 4 DIAGNOSING, 4 REPAIRING (bắt buộc có KTV)
            if idx_war < 2:
                warranty_mode = "OPEN_RECEIVED_UNASSIGNED"
            elif idx_war < 4:
                warranty_mode = "OPEN_RECEIVED_ASSIGNED"
            elif idx_war < 8:
                warranty_mode = "OPEN_DIAGNOSING"
            else:
                warranty_mode = "OPEN_REPAIRING"
        else:
            status = DeviceStatus.RETURNED_TO_SELLER
            idx_ret = seq - 111  # 0..9
            if idx_ret < 6:
                profile = "REJECTED_CRITICAL_CK25" if idx_ret % 2 == 0 else "REJECTED_LOW_SCORE"
                seller_rejected = False
            else:
                profile = "REPLACE_PIN_B" if idx_ret % 2 == 0 else "GRADE_B_CLEAN"
                seller_rejected = True
            days_ago = 3 + idx_ret * 9

        plans.append(
            _DevicePlan(
                seq=seq,
                receipt_code=receipt_code,
                imei_1=imei_1,
                imei_2=imei_2,
                model_id=model_id,
                status=status,
                missing_two_angles=missing_two_angles,
                profile=profile,
                extra_prelim_records=extra_prelim,
                refurbish_done=refurbish_done,
                seller_rejected_gate2=seller_rejected,
                days_ago_created=days_ago,
                warranty_mode=warranty_mode,
                closed_warranty_count=closed_warranty_count,
            )
        )
    return plans


def _pick_compatible_part(
    compat_map: dict[tuple[str, str], list[SparePart]],
    model_id: str,
    category: str,
) -> SparePart:
    candidates = compat_map.get((model_id, category))
    if not candidates:
        raise ValueError(f"Không tìm thấy linh kiện tương thích cho ({model_id}, {category})")
    return candidates[0]


def _build_detail_overrides(
    *,
    profile: str,
    seq: int,
    model_id: str,
    criteria_rules: dict[str, CriterionRuleBound],
    compat_map: dict[tuple[str, str], list[SparePart]],
    is_prelim: bool = False,
) -> dict[str, tuple[InspectionResultStatus, int, SparePart | None, str]]:
    """Tạo bộ sai khác BM-02 đảm bảo 100% điểm trừ nằm trong [min_deduction, max_deduction]."""
    overrides: dict[str, tuple[InspectionResultStatus, int, SparePart | None, str]] = {}

    def add_degraded(cid: str, pts: int, note: str) -> None:
        rule = criteria_rules[cid]
        overrides[cid] = (
            InspectionResultStatus.DEGRADED,
            _clamp_deduction(rule, pts),
            None,
            note,
        )

    def add_fail_replace(cid: str, pts: int, category: str | None, note: str) -> None:
        rule = criteria_rules[cid]
        part = _pick_compatible_part(compat_map, model_id, category) if category else None
        overrides[cid] = (
            InspectionResultStatus.FAIL_REPLACE,
            _clamp_deduction(rule, pts),
            part,
            note,
        )

    # Phiếu kiểm định sơ bộ vòng 1 (không bao giờ đánh REJECTED cho máy đạt chuẩn)
    if is_prelim:
        add_degraded("CK01", 3 + (seq % 3), "Ghi nhận xước mảnh khung viền ở vòng kiểm tra sơ bộ")
        if seq % 2 == 0:
            add_degraded("CK08", 4 + (seq % 3), "Kiểm tra sơ bộ pin còn khoảng 84-86%")
        if seq % 3 == 0:
            add_degraded("CK03", 2 + (seq % 2), "Cần kiểm tra lại áp suất zoăng kháng nước")
        if seq % 5 == 0:
            add_degraded("CK15", 3, "Loa ngoài bám bụi nhẹ, cần vệ sinh lưới loa kiểm lại")
        if seq % 7 == 0:
            add_degraded("CK18", 2, "Cụm phím âm lượng hơi cứng nhẹ trước khi vệ sinh")
        return overrides

    if profile == "GRADE_A_CLEAN":
        if seq % 2 == 0:
            add_degraded("CK01", 2 + (seq % 3), "Xước dăm rất nhẹ viền máy")
        if seq % 3 == 0:
            add_degraded("CK08", 3 + (seq % 2), "Dung lượng pin đạt 89-93%")
        if seq % 4 == 0:
            add_degraded("CK03", 2, "Áp suất giảm nhẹ theo thời gian sử dụng")
    elif profile == "GRADE_B_CLEAN":
        add_degraded("CK01", 5, "Xước nhẹ cạnh khung và góc trên")
        add_degraded("CK02", 4, "Xước mảnh mặt lưng kính")
        add_degraded("CK08", 5, "Pin còn 82%, chưa cần thay thế ngay")
        if seq % 2 == 0:
            add_degraded("CK20", 3, "Cảm biến tiệm cận phản hồi chậm nhẹ")
        else:
            add_degraded("CK24", 3, "Tốc độ truyền dữ liệu USB mức trung bình")
    elif profile == "GRADE_C_CLEAN":
        add_degraded("CK01", 7, "Cấn nhẹ hai góc khung viền")
        add_degraded("CK02", 5, "Trầy xước mặt lưng khá rõ")
        add_degraded("CK04", 10, "Màn hình ám nhẹ nền trắng")
        add_degraded("CK08", 6, "Pin còn 80%, chai nhẹ")
        add_degraded("CK21", 2, "Bộ rung hơi yếu so với máy mới")
    elif profile == "REPLACE_PIN_B":
        add_degraded("CK01", 3 + (seq % 3), "Xước nhẹ viền cạnh dưới")
        add_fail_replace("CK08", 8, "PIN", "Pin chai dưới 76%, đề xuất thay pin chính hãng")
        if seq % 3 == 0:
            add_degraded("CK03", 3, "Zoăng áp suất giảm sau quá trình sử dụng")
    elif profile == "REPLACE_CHARGE_B":
        add_degraded("CK02", 4, "Xước dăm nhẹ mặt lưng")
        add_degraded("CK08", 4, "Pin còn 84%")
        add_fail_replace("CK10", 6, "CONG_SAC", "Chân sạc lỏng tiếp xúc, cần thay cụm cổng sạc")
    elif profile == "REPLACE_AUDIO_B":
        add_degraded("CK01", 4, "Phẩy nhẹ cạnh camera")
        add_degraded("CK18", 2, "Nút nguồn độ nảy trung bình")
        add_fail_replace(
            "CK15",
            5,
            "AM_THANH",
            "Loa ngoài rè ở mức âm lượng lớn, đề xuất thay cụm loa",
        )
    elif profile == "REPLACE_SCREEN_C":
        add_degraded("CK01", 4, "Cấn nhẹ khung góc trái")
        add_fail_replace(
            "CK04",
            15,
            "MAN_HINH",
            "Màn hình xuất hiện sọc xanh mảnh, cần thay cụm màn hình",
        )
        if seq % 2 == 0:
            add_degraded("CK08", 5, "Pin đạt 83%")
    elif profile == "REPLACE_CAMERA_C":
        add_degraded("CK02", 4, "Xước nhẹ viền cụm camera")
        add_fail_replace(
            "CK12",
            10,
            "CAMERA",
            "Camera sau lỗi chống rung OIS mờ nét, đề xuất thay cụm",
        )
        add_degraded("CK23", 5, "Tín hiệu Wi-Fi 5GHz suy hao nhẹ ở khoảng cách xa")
    elif profile == "REJECTED_CRITICAL_CK25":
        add_degraded("CK04", 12, "Màn hình có vệt ám nhiệt")
        add_degraded("CK22", 10, "Sóng di động chập chờn không ổn định")
        add_fail_replace(
            "CK25",
            35,
            "IC_BO_MACH",
            "Bo mạch chính ăn dòng chờ bất thường và sập nguồn tải nặng — Loại Cổng 1",
        )
    elif profile == "REJECTED_LOW_SCORE":
        add_degraded("CK04", 20, "Màn hình lưu ảnh và ám màu nặng")
        add_degraded("CK06", 15, "Loạn cảm ứng vùng cạnh dưới")
        add_degraded("CK19", 12, "Lỗi sinh trắc học không nhận diện được")
        add_degraded("CK08", 6, "Pin chai nặng chỉ còn 68%")
    else:
        raise ValueError(f"Profile kiểm định không hợp lệ: {profile}")

    return overrides


# ---------------------------------------------------------------------------
# 7. Hàm điều phối chính (Idempotent, Batch-flushed, Tuân thủ 3 Trigger BR-04)
# ---------------------------------------------------------------------------


def seed_full_sample_data(
    session: Session,
    *,
    upload_root: Path | None = None,
) -> FullSeedSummary:
    """Nạp đầy đủ dữ liệu mẫu 14 bảng quy mô PI 4.2 (BE-033 + AI-011), an toàn chạy lặp lại."""
    resolved_upload_root = upload_root or settings.upload_path

    # Bước 1: Đảm bảo nền BE-010 (25 tiêu chí, 3 users, 3 models) & BE-017 (5 models, 20 parts)
    seed_base_data(session)
    seed_early_inventory_data(session)

    # Bước 2: Upsert mở rộng nhân sự, 12 dòng máy, 56 linh kiện, ~120 compat & 65 khách hàng
    users_by_username = _upsert_extra_users(session)
    models_by_id = _upsert_extra_device_models(session)
    _, compat_map = _upsert_extra_spare_parts_and_compatibilities(session, models_by_id)
    sellers, buyers = _upsert_sample_customers(session)

    criteria_list = list(
        session.scalars(
            select(InspectionCriterion).order_by(InspectionCriterion.display_order.asc())
        ).all()
    )
    criteria_rules = {
        c.criteria_id: CriterionRuleBound(
            criteria_id=c.criteria_id,
            min_deduction=c.min_deduction,
            max_deduction=c.max_deduction,
            is_critical=c.is_critical,
        )
        for c in criteria_list
    }

    active_admins = [users_by_username["admin"], users_by_username["admin_ops"]]
    active_sales = [
        users_by_username["salesperson"],
        users_by_username["sales_lan"],
        users_by_username["sales_minh"],
    ]
    active_techs = [
        users_by_username["technician"],
        users_by_username["tech_nam"],
        users_by_username["tech_huy"],
    ]

    # Bước 3: Kiểm tra idempotent 120 thiết bị REC-SEED-0001..0120 bằng 1 query
    plans = _build_120_device_plans()
    existing_codes = set(
        session.scalars(
            select(Device.receipt_code).where(Device.receipt_code.like("REC-SEED-%"))
        ).all()
    )

    new_devices: list[Device] = []
    new_images: list[DeviceImage] = []
    new_records: list[InspectionRecord] = []
    new_details: list[InspectionDetail] = []
    new_replacements: list[ReplacementHistory] = []
    records_to_lock: list[tuple[InspectionRecord, datetime]] = []
    new_invoices: list[SalesInvoice] = []
    new_warranties: list[WarrantyTicket] = []
    new_audit_logs: list[AuditLog] = []

    created_now = 0
    skipped_now = 0

    for plan in plans:
        if plan.receipt_code in existing_codes:
            skipped_now += 1
            continue

        created_now += 1
        model = models_by_id[plan.model_id]
        model_label = f"{model.brand} {model.model_name}"
        seller = sellers[(plan.seq - 1) % len(sellers)]
        sales_actor = active_sales[(plan.seq - 1) % len(active_sales)]
        tech_actor = active_techs[(plan.seq - 1) % len(active_techs)]
        admin_actor = active_admins[(plan.seq - 1) % len(active_admins)]

        created_at = _BASE_ANCHOR_UTC - timedelta(
            days=plan.days_ago_created,
            hours=(plan.seq % 8),
            minutes=(plan.seq * 7) % 60,
        )
        device_id = _sid(f"device:{plan.receipt_code}")
        is_locked_stage = plan.status in (
            DeviceStatus.LOCKED,
            DeviceStatus.READY_FOR_SALE,
            DeviceStatus.SOLD,
            DeviceStatus.IN_WARRANTY,
        )
        qr_code = _qr_token(plan.receipt_code) if is_locked_stage else None
        brand_colors = _COLORS_BY_BRAND.get(model.brand, ("Đen", "Bạc"))
        color = brand_colors[plan.seq % len(brand_colors)]
        serial_number = f"SN{model.brand[:2].upper()}{plan.seq:04d}VN{(plan.seq * 13) % 97:02d}"

        device = Device(
            device_id=device_id,
            receipt_code=plan.receipt_code,
            model_id=plan.model_id,
            seller_id=seller.customer_id,
            received_by=sales_actor.user_id,
            imei_1=plan.imei_1,
            imei_2=plan.imei_2,
            serial_number=serial_number,
            color=color,
            accessories_note=_ACCESSORIES_SAMPLES[plan.seq % len(_ACCESSORIES_SAMPLES)],
            initial_condition_note=(
                f"Tiếp nhận kiểm định tiêu chuẩn ({model_label} {model.storage_capacity})"
            ),
            qr_code=qr_code,
            specs_json={
                "storage": model.storage_capacity,
                "device_type": model.device_type,
                "sim_type": "Nano SIM + eSIM" if plan.imei_2 else "1 SIM 5G",
            },
            status=plan.status.value,
            created_at=created_at,
            updated_at=created_at + timedelta(hours=3),
        )
        new_devices.append(device)

        # Nhật ký tiếp nhận BM-01 (tuyệt đối 0 PII)
        new_audit_logs.append(
            AuditLog(
                log_id=_sid(f"audit:receive:{plan.receipt_code}"),
                actor_id=sales_actor.user_id,
                action="DEVICE_RECEIVE",
                entity_name="devices",
                entity_id=device_id,
                payload_json={
                    "receipt_code": plan.receipt_code,
                    "model_id": plan.model_id,
                    "status": DeviceStatus.PENDING_INSPECTION.value,
                },
                created_at=created_at,
            )
        )

        # Ảnh 4 góc hiện trạng (TR-01)
        angles = (ImageType.FRONT, ImageType.BACK) if plan.missing_two_angles else _FOUR_ANGLES
        for a_idx, angle in enumerate(angles):
            img_url = _ensure_seed_asset_image(
                resolved_upload_root,
                plan.model_id,
                model_label,
                angle,
            )
            new_images.append(
                DeviceImage(
                    image_id=_sid(f"img:{plan.receipt_code}:{angle.value}"),
                    device_id=device_id,
                    image_type=angle.value,
                    image_url=img_url,
                    uploaded_by=sales_actor.user_id,
                    created_at=created_at + timedelta(minutes=3 + a_idx),
                )
            )

        if plan.status == DeviceStatus.PENDING_INSPECTION:
            continue

        # Khóa nhận máy kiểm định (TR-02)
        new_audit_logs.append(
            AuditLog(
                log_id=_sid(f"audit:start:{plan.receipt_code}"),
                actor_id=tech_actor.user_id,
                action="START_INSPECTION",
                entity_name="devices",
                entity_id=device_id,
                payload_json={
                    "receipt_code": plan.receipt_code,
                    "from_status": DeviceStatus.PENDING_INSPECTION.value,
                    "to_status": DeviceStatus.INSPECTING.value,
                },
                created_at=created_at + timedelta(minutes=25),
            )
        )

        if plan.status == DeviceStatus.INSPECTING:
            continue

        # Các phiếu kiểm định sơ bộ trước phiếu chính thức (đạt >= 200 phiếu toàn hệ thống)
        for p_idx in range(plan.extra_prelim_records):
            prelim_tech = active_techs[(plan.seq + p_idx) % len(active_techs)]
            prelim_id = _sid(f"record:prelim:{plan.receipt_code}:{p_idx + 1}")
            prelim_overrides = _build_detail_overrides(
                profile=plan.profile,
                seq=plan.seq + p_idx * 3,
                model_id=plan.model_id,
                criteria_rules=criteria_rules,
                compat_map=compat_map,
                is_prelim=True,
            )
            prelim_scoring_inputs: list[ScoringItemInput] = []
            for criterion in criteria_list:
                if criterion.criteria_id in prelim_overrides:
                    st, pts, part, note = prelim_overrides[criterion.criteria_id]
                else:
                    st, pts, part, note = (
                        InspectionResultStatus.PASS,
                        0,
                        None,
                        "Đạt chuẩn kiểm tra sơ bộ",
                    )
                prelim_scoring_inputs.append(
                    ScoringItemInput(
                        criteria_id=criterion.criteria_id,
                        result_status=st,
                        deducted_points=pts,
                        is_critical=criterion.is_critical,
                        part_cost=part.unit_price if part is not None else Decimal("0.00"),
                    )
                )
                new_details.append(
                    InspectionDetail(
                        detail_id=_sid(f"detail:{prelim_id}:{criterion.criteria_id}"),
                        record_id=prelim_id,
                        criteria_id=criterion.criteria_id,
                        result_status=st.value,
                        deducted_points=pts,
                        suggested_part_id=part.part_id if part is not None else None,
                        note=note,
                    )
                )

            prelim_pricing = InspectionPricingService.evaluate(
                prelim_scoring_inputs,
                base_market_price=model.base_market_price,
                criteria_rules=criteria_rules,
                require_all_criteria=True,
            )
            new_records.append(
                InspectionRecord(
                    record_id=prelim_id,
                    device_id=device_id,
                    technician_id=prelim_tech.user_id,
                    approved_by=None,
                    client_offline_id=f"seed-offline-{plan.seq:04d}-p{p_idx + 1}",
                    overall_score=prelim_pricing.overall_score,
                    overall_grade=prelim_pricing.overall_grade.value,
                    total_replacement_cost=prelim_pricing.total_replacement_cost,
                    suggested_price=prelim_pricing.suggested_price,
                    final_retail_price=None,
                    seller_agreed=None,
                    is_locked=False,
                    locked_at=None,
                    created_at=created_at + timedelta(minutes=40 + p_idx * 25),
                )
            )

        # Phiếu kiểm định chính thức (mới nhất, khớp hoàn toàn trạng thái thiết bị)
        main_rec_id = _sid(f"record:main:{plan.receipt_code}")
        main_overrides = _build_detail_overrides(
            profile=plan.profile,
            seq=plan.seq,
            model_id=plan.model_id,
            criteria_rules=criteria_rules,
            compat_map=compat_map,
            is_prelim=False,
        )
        defect_img_url: str | None = None
        has_fail_replace = any(
            st == InspectionResultStatus.FAIL_REPLACE for st, _, _, _ in main_overrides.values()
        )
        if has_fail_replace:
            defect_img_url = _ensure_seed_asset_image(
                resolved_upload_root,
                plan.model_id,
                model_label,
                ImageType.INSPECTION_DEFECT,
            )
            new_images.append(
                DeviceImage(
                    image_id=_sid(f"img:{plan.receipt_code}:defect"),
                    device_id=device_id,
                    image_type=ImageType.INSPECTION_DEFECT.value,
                    image_url=defect_img_url,
                    uploaded_by=tech_actor.user_id,
                    created_at=created_at + timedelta(hours=1, minutes=40),
                )
            )

        main_scoring_inputs: list[ScoringItemInput] = []
        fail_replace_parts: list[tuple[str, SparePart]] = []
        for criterion in criteria_list:
            if criterion.criteria_id in main_overrides:
                st, pts, part, note = main_overrides[criterion.criteria_id]
            else:
                st, pts, part, note = (
                    InspectionResultStatus.PASS,
                    0,
                    None,
                    "Đạt tiêu chuẩn kỹ thuật BM-02",
                )
            main_scoring_inputs.append(
                ScoringItemInput(
                    criteria_id=criterion.criteria_id,
                    result_status=st,
                    deducted_points=pts,
                    is_critical=criterion.is_critical,
                    part_cost=part.unit_price if part is not None else Decimal("0.00"),
                )
            )
            if st == InspectionResultStatus.FAIL_REPLACE and part is not None:
                fail_replace_parts.append((criterion.criteria_id, part))
            new_details.append(
                InspectionDetail(
                    detail_id=_sid(f"detail:{main_rec_id}:{criterion.criteria_id}"),
                    record_id=main_rec_id,
                    criteria_id=criterion.criteria_id,
                    result_status=st.value,
                    deducted_points=pts,
                    suggested_part_id=part.part_id if part is not None else None,
                    note=note,
                    evidence_image_url=(
                        defect_img_url if st == InspectionResultStatus.FAIL_REPLACE else None
                    ),
                )
            )

        # Đánh giá ban đầu tại thời điểm nộp phiếu BM-02 (tính suggested_price Cổng 2)
        initial_pricing = InspectionPricingService.evaluate(
            main_scoring_inputs,
            base_market_price=model.base_market_price,
            criteria_rules=criteria_rules,
            require_all_criteria=True,
        )

        # Xác định bản ghi replacement_history khi máy đã qua Cổng 3 (REFURBISHING -> IN_WARRANTY)
        has_passed_gate3 = (
            plan.status
            in (
                DeviceStatus.REFURBISHING,
                DeviceStatus.LOCKED,
                DeviceStatus.READY_FOR_SALE,
                DeviceStatus.SOLD,
                DeviceStatus.IN_WARRANTY,
            )
            and bool(fail_replace_parts)
        )
        completed_replaced_cids: frozenset[str] = frozenset()
        actual_rep_cost = initial_pricing.total_replacement_cost

        if has_passed_gate3:
            actual_rep_cost = sum(
                (part.unit_price for _, part in fail_replace_parts),
                Decimal("0.00"),
            ).quantize(_TWO_PLACES, rounding=ROUND_HALF_UP)
            for cid, part in fail_replace_parts:
                new_replacements.append(
                    ReplacementHistory(
                        replacement_id=_sid(f"rep:{main_rec_id}:{cid}"),
                        device_id=device_id,
                        record_id=main_rec_id,
                        part_id=part.part_id,
                        criteria_id=cid,
                        quantity=1,
                        unit_cost_snapshot=part.unit_price,
                        approved_by=admin_actor.user_id,
                        replaced_by=tech_actor.user_id if plan.refurbish_done else None,
                        replaced_at=created_at + timedelta(hours=2, minutes=15),
                    )
                )
            if plan.refurbish_done:
                completed_replaced_cids = frozenset(cid for cid, _ in fail_replace_parts)

        # Tính điểm/hạng sau hoàn tất thay linh kiện (giữ nguyên suggested_price Cổng 2)
        final_pricing = InspectionPricingService.evaluate(
            main_scoring_inputs,
            base_market_price=model.base_market_price,
            total_replacement_cost=actual_rep_cost,
            replaced_criteria_ids=completed_replaced_cids,
            criteria_rules=criteria_rules,
            require_all_criteria=True,
        )

        if initial_pricing.is_rejected:
            seller_agreed: bool | None = None
        elif plan.seller_rejected_gate2:
            seller_agreed = False
        else:
            seller_agreed = True

        final_retail_price = (
            _round_retail_price(initial_pricing.suggested_price, final_pricing.overall_grade)
            if is_locked_stage
            else None
        )
        record_created_at = created_at + timedelta(hours=1, minutes=50)

        # Lưu ý BR-04: LUÔN insert is_locked=False trước, sau khi flush hết bảng con mới khóa!
        main_record = InspectionRecord(
            record_id=main_rec_id,
            device_id=device_id,
            technician_id=tech_actor.user_id,
            approved_by=admin_actor.user_id if is_locked_stage else None,
            client_offline_id=f"seed-offline-{plan.seq:04d}-main",
            overall_score=final_pricing.overall_score,
            overall_grade=final_pricing.overall_grade.value,
            total_replacement_cost=actual_rep_cost,
            suggested_price=initial_pricing.suggested_price,
            final_retail_price=final_retail_price,
            seller_agreed=seller_agreed,
            is_locked=False,
            locked_at=None,
            created_at=record_created_at,
        )
        new_records.append(main_record)

        if is_locked_stage:
            lock_time = created_at + timedelta(hours=2, minutes=45)
            records_to_lock.append((main_record, lock_time))
            new_audit_logs.append(
                AuditLog(
                    log_id=_sid(f"audit:lock:{plan.receipt_code}"),
                    actor_id=admin_actor.user_id,
                    action="INSPECTION_LOCK",
                    entity_name="inspection_records",
                    entity_id=main_rec_id,
                    payload_json={
                        "device_id": device_id,
                        "receipt_code": plan.receipt_code,
                        "overall_score": final_pricing.overall_score,
                        "overall_grade": final_pricing.overall_grade.value,
                        "final_retail_price": str(final_retail_price),
                    },
                    created_at=lock_time,
                )
            )
        elif initial_pricing.is_rejected:
            new_audit_logs.append(
                AuditLog(
                    log_id=_sid(f"audit:gate1:{plan.receipt_code}"),
                    actor_id=tech_actor.user_id,
                    action="GATE1_REJECTED",
                    entity_name="devices",
                    entity_id=device_id,
                    payload_json={
                        "record_id": main_rec_id,
                        "receipt_code": plan.receipt_code,
                        "overall_score": final_pricing.overall_score,
                        "overall_grade": OverallGrade.REJECTED.value,
                    },
                    created_at=record_created_at + timedelta(minutes=1),
                )
            )

        if plan.status in (
            DeviceStatus.READY_FOR_SALE,
            DeviceStatus.SOLD,
            DeviceStatus.IN_WARRANTY,
        ):
            new_audit_logs.append(
                AuditLog(
                    log_id=_sid(f"audit:ready:{plan.receipt_code}"),
                    actor_id=sales_actor.user_id,
                    action="DEVICE_MARK_READY",
                    entity_name="devices",
                    entity_id=device_id,
                    payload_json={
                        "receipt_code": plan.receipt_code,
                        "from_status": DeviceStatus.LOCKED.value,
                        "to_status": DeviceStatus.READY_FOR_SALE.value,
                    },
                    created_at=created_at + timedelta(hours=3, minutes=15),
                )
            )

        # Hóa đơn bán lẻ (54 hóa đơn cho 42 máy SOLD + 12 máy IN_WARRANTY)
        if plan.status in (DeviceStatus.SOLD, DeviceStatus.IN_WARRANTY):
            invoice_id = _sid(f"invoice:{plan.receipt_code}")
            invoice_code = f"INV-SEED-{plan.seq:04d}"
            buyer = buyers[(plan.seq - 1) % len(buyers)]
            sold_at = created_at + timedelta(hours=5)
            warranty_months = InspectionPricingService.recommended_warranty_months(
                final_pricing.overall_grade
            )
            assert warranty_months in (3, 6, 12)
            start_d = sold_at.date()
            end_d = SalesService.add_calendar_months(start_d, warranty_months)
            payment_method = (
                PaymentMethod.BANK_TRANSFER,
                PaymentMethod.CASH,
                PaymentMethod.CARD,
            )[plan.seq % 3]
            assert final_retail_price is not None

            new_invoices.append(
                SalesInvoice(
                    invoice_id=invoice_id,
                    invoice_code=invoice_code,
                    device_id=device_id,
                    buyer_id=buyer.customer_id,
                    salesperson_id=sales_actor.user_id,
                    sale_price=final_retail_price,
                    payment_method=payment_method.value,
                    warranty_months=warranty_months,
                    warranty_start_date=start_d,
                    warranty_end_date=end_d,
                    sold_at=sold_at,
                )
            )
            new_audit_logs.append(
                AuditLog(
                    log_id=_sid(f"audit:sale:{plan.receipt_code}"),
                    actor_id=sales_actor.user_id,
                    action="SALE_INVOICE_CREATE",
                    entity_name="sales_invoices",
                    entity_id=invoice_id,
                    payload_json={
                        "device_id": device_id,
                        "receipt_code": plan.receipt_code,
                        "invoice_code": invoice_code,
                        "overall_grade": final_pricing.overall_grade.value,
                        "sale_price": str(final_retail_price),
                        "payment_method": payment_method.value,
                        "warranty_months": warranty_months,
                    },
                    created_at=sold_at,
                )
            )

            # Phiếu bảo hành mở (12 phiếu gắn 12 máy IN_WARRANTY)
            if plan.warranty_mode is not None:
                ticket_id = _sid(f"warranty:open:{plan.receipt_code}")
                ticket_code = f"WAR-SEED-{plan.seq:04d}-O1"
                intake_img_url = _ensure_seed_asset_image(
                    resolved_upload_root,
                    plan.model_id,
                    model_label,
                    ImageType.WARRANTY_INTAKE,
                )
                new_images.append(
                    DeviceImage(
                        image_id=_sid(f"img:{plan.receipt_code}:warranty"),
                        device_id=device_id,
                        image_type=ImageType.WARRANTY_INTAKE.value,
                        image_url=intake_img_url,
                        uploaded_by=sales_actor.user_id,
                        created_at=sold_at + timedelta(days=2),
                    )
                )
                if plan.warranty_mode == "OPEN_RECEIVED_UNASSIGNED":
                    wt_status = WarrantyTicketStatus.RECEIVED
                    assigned_tech_id = None
                elif plan.warranty_mode == "OPEN_RECEIVED_ASSIGNED":
                    wt_status = WarrantyTicketStatus.RECEIVED
                    assigned_tech_id = tech_actor.user_id
                elif plan.warranty_mode == "OPEN_DIAGNOSING":
                    wt_status = WarrantyTicketStatus.DIAGNOSING
                    assigned_tech_id = tech_actor.user_id
                else:
                    # Guardrail Phase 8.5: REPAIRING bắt buộc có technician_id IS NOT NULL
                    wt_status = WarrantyTicketStatus.REPAIRING
                    assigned_tech_id = tech_actor.user_id

                wt_created = sold_at + timedelta(days=2, hours=1)
                new_warranties.append(
                    WarrantyTicket(
                        ticket_id=ticket_id,
                        ticket_code=ticket_code,
                        device_id=device_id,
                        invoice_id=invoice_id,
                        received_by=sales_actor.user_id,
                        technician_id=assigned_tech_id,
                        issue_description=_WARRANTY_ISSUES[plan.seq % len(_WARRANTY_ISSUES)],
                        intake_image_url=intake_img_url,
                        ticket_status=wt_status.value,
                        resolution_note=None,
                        created_at=wt_created,
                        closed_at=None,
                    )
                )
                new_audit_logs.append(
                    AuditLog(
                        log_id=_sid(f"audit:war:{ticket_code}"),
                        actor_id=sales_actor.user_id,
                        action="WARRANTY_TICKET_CREATE",
                        entity_name="warranty_tickets",
                        entity_id=ticket_id,
                        payload_json={
                            "device_id": device_id,
                            "ticket_code": ticket_code,
                            "ticket_status": wt_status.value,
                        },
                        created_at=wt_created,
                    )
                )

            # Phiếu bảo hành đã đóng (48 phiếu gắn 42 máy SOLD: 36 COMPLETED + 12 REJECTED)
            for cw_idx in range(plan.closed_warranty_count):
                ticket_id = _sid(f"warranty:closed:{plan.receipt_code}:{cw_idx + 1}")
                ticket_code = f"WAR-SEED-{plan.seq:04d}-C{cw_idx + 1}"
                is_rejected_wt = (plan.seq + cw_idx) % 4 == 0
                wt_status = (
                    WarrantyTicketStatus.REJECTED
                    if is_rejected_wt
                    else WarrantyTicketStatus.COMPLETED
                )
                wt_created = sold_at + timedelta(days=3 + cw_idx * 10)
                wt_closed = wt_created + timedelta(days=1, hours=4)
                res_note = (
                    _WARRANTY_REJECTED_NOTES[(plan.seq + cw_idx) % len(_WARRANTY_REJECTED_NOTES)]
                    if is_rejected_wt
                    else _WARRANTY_COMPLETED_NOTES[
                        (plan.seq + cw_idx) % len(_WARRANTY_COMPLETED_NOTES)
                    ]
                )
                wt_tech = active_techs[(plan.seq + cw_idx) % len(active_techs)]
                new_warranties.append(
                    WarrantyTicket(
                        ticket_id=ticket_id,
                        ticket_code=ticket_code,
                        device_id=device_id,
                        invoice_id=invoice_id,
                        received_by=sales_actor.user_id,
                        technician_id=wt_tech.user_id,
                        issue_description=_WARRANTY_ISSUES[
                            (plan.seq + cw_idx) % len(_WARRANTY_ISSUES)
                        ],
                        intake_image_url=None,
                        ticket_status=wt_status.value,
                        resolution_note=res_note,
                        created_at=wt_created,
                        closed_at=wt_closed,
                    )
                )
                new_audit_logs.append(
                    AuditLog(
                        log_id=_sid(f"audit:war-close:{ticket_code}"),
                        actor_id=wt_tech.user_id,
                        action="WARRANTY_TICKET_UPDATE",
                        entity_name="warranty_tickets",
                        entity_id=ticket_id,
                        payload_json={
                            "device_id": device_id,
                            "ticket_code": ticket_code,
                            "to_status": wt_status.value,
                        },
                        created_at=wt_closed,
                    )
                )

    # Bước 4: Flush theo đúng thứ tự phụ thuộc khóa ngoại và 3 Trigger khóa bất biến BR-04
    if new_devices:
        session.add_all(new_devices)
        session.flush()
    if new_images:
        session.add_all(new_images)
        session.flush()
    if new_records:
        session.add_all(new_records)
        session.flush()
    if new_details:
        session.add_all(new_details)
        session.flush()
    if new_replacements:
        session.add_all(new_replacements)
        session.flush()

    # Chỉ bật is_locked=True SAU KHI 100% bảng con (details + replacements) đã flush xong!
    if records_to_lock:
        for record, lock_time in records_to_lock:
            record.is_locked = True
            record.locked_at = lock_time
        session.flush()

    if new_invoices:
        session.add_all(new_invoices)
        session.flush()
    if new_warranties:
        session.add_all(new_warranties)
        session.flush()
    if new_audit_logs:
        session.add_all(new_audit_logs)
        session.flush()

    session.commit()

    def _count(model_cls: type) -> int:
        return int(session.scalar(select(func.count()).select_from(model_cls)) or 0)

    return FullSeedSummary(
        users_total=_count(User),
        customers_total=_count(Customer),
        device_models_total=_count(DeviceModel),
        devices_total=_count(Device),
        device_images_total=_count(DeviceImage),
        inspection_criteria_total=_count(InspectionCriterion),
        inspection_records_total=_count(InspectionRecord),
        inspection_details_total=_count(InspectionDetail),
        spare_parts_total=_count(SparePart),
        part_compatibilities_total=_count(PartCompatibility),
        replacement_history_total=_count(ReplacementHistory),
        sales_invoices_total=_count(SalesInvoice),
        warranty_tickets_total=_count(WarrantyTicket),
        audit_logs_total=_count(AuditLog),
        devices_created_now=created_now,
        devices_skipped_now=skipped_now,
    )


def main() -> None:
    """Điểm vào CLI nạp tập dữ liệu mẫu toàn hệ thống PI 4.2 (BE-033 + AI-011)."""
    setup_logging()
    with SessionLocal() as session:
        summary = seed_full_sample_data(session)

    counts = summary.as_table_counts()
    logger.info(
        "Seed toàn hệ thống (BE-033 + AI-011) hoàn tất: +%d máy mới, %d máy giữ nguyên | "
        "14 bảng: %s",
        summary.devices_created_now,
        summary.devices_skipped_now,
        counts,
    )
    print(
        f"Seed full PI 4.2 hoan tat (+{summary.devices_created_now} may moi, "
        f"{summary.devices_skipped_now} giu nguyen): "
        f"devices={summary.devices_total}, inspections={summary.inspection_records_total}, "
        f"details={summary.inspection_details_total}, spare_parts={summary.spare_parts_total}, "
        f"compat={summary.part_compatibilities_total}, invoices={summary.sales_invoices_total}, "
        f"warranties={summary.warranty_tickets_total}, audit_logs={summary.audit_logs_total}"
    )


if __name__ == "__main__":
    main()
