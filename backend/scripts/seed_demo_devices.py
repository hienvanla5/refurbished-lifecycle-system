"""Script nạp dữ liệu mẫu đa dạng (12 thiết bị) phục vụ demo & kiểm định UX/UI Web Dashboard.

Chạy thủ công:
    backend/venv/Scripts/python.exe backend/scripts/seed_demo_devices.py

Đặc tính:
- Idempotent: kiểm tra theo `receipt_code` (`REC-DEMO-0001`..`REC-DEMO-0013`), bỏ qua máy đã tồn tại
  nên tuyệt đối không vi phạm trigger khóa bất biến BR-04 khi chạy lại nhiều lần.
- Phủ đủ 5 dòng máy (`iPhone 14 Pro`, `iPhone 15 Pro Max`, `Galaxy S23 Ultra`, `Xiaomi 14`,
  `iPad Air 5`), đủ 9 trạng thái vòng đời, 10 người bán, máy thiếu ảnh `2/4`, cặp đối chiếu
  BR-03 (`96/100 Hạng B` đã thay 1 pin vs `96/100 Hạng A` nguyên bản), 2 máy `LOCKED` sẵn sàng
  test in tem QR hàng loạt, 1 máy `IN_WARRANTY` và 1 máy `RETURNED_TO_SELLER` bị loại đầu vào.
"""

from __future__ import annotations

import sys
from datetime import date, datetime, timedelta
from decimal import Decimal
from pathlib import Path
from uuid import NAMESPACE_DNS, uuid5

from PIL import Image, ImageDraw
from sqlalchemy import select
from sqlalchemy.orm import Session

_BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(_BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(_BACKEND_DIR))

from app.core.config import settings  # noqa: E402
from app.core.logging import get_logger, setup_logging  # noqa: E402
from app.db.seed import seed_base_data  # noqa: E402
from app.db.seed_inventory import seed_early_inventory_data  # noqa: E402
from app.db.session import SessionLocal  # noqa: E402
from app.models import (  # noqa: E402
    AuditLog,
    Customer,
    CustomerType,
    Device,
    DeviceImage,
    DeviceStatus,
    ImageType,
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
from app.models.common import generate_uuid_str  # noqa: E402

logger = get_logger(__name__)
_DEMO_NS = uuid5(NAMESPACE_DNS, "refurbished-lifecycle.demo-devices.v1")

_ANGLE_PALETTE = {
    ImageType.FRONT: ((15, 23, 42), (15, 118, 110), "MAT TRUOC"),
    ImageType.BACK: ((30, 41, 59), (2, 132, 199), "MAT SAU"),
    ImageType.LEFT_EDGE: ((51, 65, 85), (13, 148, 136), "CANH TRAI"),
    ImageType.RIGHT_EDGE: ((71, 85, 105), (5, 150, 105), "CANH PHAI"),
}


def _stable_id(key: str) -> str:
    return str(uuid5(_DEMO_NS, key))


def _stable_qr_token(seed_key: str) -> str:
    part1 = uuid5(_DEMO_NS, f"qr1:{seed_key}").hex
    part2 = uuid5(_DEMO_NS, f"qr2:{seed_key}").hex
    return f"{part1}{part2}"


def _write_demo_image(device_id: str, angle: ImageType, model_label: str) -> str:
    """Sinh ảnh PNG tối giản hợp lệ vào UPLOAD_DIR để gallery hiển thị thật không bị 404."""
    target_dir = settings.upload_path / "devices" / device_id
    target_dir.mkdir(parents=True, exist_ok=True)
    filename = f"demo_{angle.value.lower()}.png"
    file_path = target_dir / filename

    if not file_path.exists():
        bg, accent, angle_text = _ANGLE_PALETTE.get(
            angle,
            ((30, 41, 59), (15, 118, 110), angle.value),
        )
        img = Image.new("RGB", (640, 480), color=bg)
        draw = ImageDraw.Draw(img)
        draw.rounded_rectangle([40, 40, 600, 440], radius=24, outline=accent, width=6)
        draw.rounded_rectangle(
            [220, 95, 420, 385],
            radius=28,
            fill=(248, 250, 252),
            outline=accent,
            width=4,
        )
        draw.text((246, 215), angle_text, fill=(15, 23, 42))
        draw.text((236, 245), model_label[:22], fill=(71, 85, 105))
        img.save(file_path, format="PNG")

    return f"/uploads/devices/{device_id}/{filename}"


def _get_or_create_customer(
    session: Session,
    *,
    key: str,
    full_name: str,
    phone_number: str,
    cccd_number: str,
    address: str,
    customer_type: CustomerType = CustomerType.SELLER,
) -> Customer:
    cid = _stable_id(f"customer:{key}")
    existing = session.get(Customer, cid)
    if existing is not None:
        return existing
    customer = Customer(
        customer_id=cid,
        full_name=full_name,
        phone_number=phone_number,
        cccd_number=cccd_number,
        customer_type=customer_type.value,
        address=address,
    )
    session.add(customer)
    session.flush()
    return customer


def _add_25_details(
    session: Session,
    *,
    record_id: str,
    criteria_list: list[InspectionCriterion],
    overrides: dict[str, tuple[InspectionResultStatus, int, str | None, str]],
) -> None:
    """Nạp đủ 25 hạng mục CK01..CK25 cho 1 phiếu kiểm định."""
    for criterion in criteria_list:
        if criterion.criteria_id in overrides:
            res_status, deducted, part_id, note = overrides[criterion.criteria_id]
        else:
            res_status = InspectionResultStatus.PASS
            deducted = 0
            part_id = None
            note = "Đạt tiêu chuẩn kỹ thuật"

        session.add(
            InspectionDetail(
                detail_id=generate_uuid_str(),
                record_id=record_id,
                criteria_id=criterion.criteria_id,
                result_status=res_status.value,
                deducted_points=deducted,
                suggested_part_id=part_id,
                note=note,
            )
        )


def seed_demo_devices(session: Session) -> tuple[int, int]:
    """Tạo 12 thiết bị mẫu đa dạng; trả về (created_count, skipped_count)."""
    sales_user = session.scalar(select(User).where(User.username == "salesperson"))
    tech_user = session.scalar(select(User).where(User.username == "technician"))
    admin_user = session.scalar(select(User).where(User.username == "admin"))
    if not (sales_user and tech_user and admin_user):
        raise RuntimeError("Thiếu tài khoản nền. Hãy chạy make db-seed trước.")

    criteria_list = list(
        session.scalars(
            select(InspectionCriterion).order_by(InspectionCriterion.display_order.asc())
        ).all()
    )
    parts_by_code = {
        p.part_code: p for p in session.scalars(select(SparePart)).all()
    }

    sellers = [
        _get_or_create_customer(
            session,
            key="s1",
            full_name="Nguyễn Minh Quân",
            phone_number="0904112233",
            cccd_number="001095001122",
            address="42 Trần Duy Hưng, Cầu Giấy, Hà Nội",
        ),
        _get_or_create_customer(
            session,
            key="s2",
            full_name="Trần Thị Lan Anh",
            phone_number="0915223344",
            cccd_number="001196002233",
            address="18 Thái Hà, Đống Đa, Hà Nội",
        ),
        _get_or_create_customer(
            session,
            key="s3",
            full_name="Lê Hoàng Nam",
            phone_number="0988334455",
            cccd_number="001092003344",
            address="75 Xã Đàn, Đống Đa, Hà Nội",
        ),
        _get_or_create_customer(
            session,
            key="s4",
            full_name="Phạm Khánh Linh",
            phone_number="0976445566",
            cccd_number="001199004455",
            address="108 Xuân Thủy, Cầu Giấy, Hà Nội",
        ),
        _get_or_create_customer(
            session,
            key="s5",
            full_name="Vũ Đức Thịnh",
            phone_number="0934556677",
            cccd_number="001090005566",
            address="210 Minh Khai, Hai Bà Trưng, Hà Nội",
        ),
        _get_or_create_customer(
            session,
            key="s6",
            full_name="Đặng Thu Trang",
            phone_number="0962667788",
            cccd_number="001197006677",
            address="55 Nguyễn Chí Thanh, Ba Đình, Hà Nội",
        ),
        _get_or_create_customer(
            session,
            key="s7",
            full_name="Bùi Quang Huy",
            phone_number="0943778899",
            cccd_number="001094007788",
            address="14 Láng Hạ, Đống Đa, Hà Nội",
        ),
        _get_or_create_customer(
            session,
            key="s8",
            full_name="Hoàng Hải Yến",
            phone_number="0908889900",
            cccd_number="001198008899",
            address="89 Kim Mã, Ba Đình, Hà Nội",
        ),
        _get_or_create_customer(
            session,
            key="s9",
            full_name="Đỗ Tuấn Kiệt",
            phone_number="0919990011",
            cccd_number="001093009900",
            address="312 Nguyễn Trãi, Thanh Xuân, Hà Nội",
        ),
        _get_or_create_customer(
            session,
            key="s10",
            full_name="Ngô Phương Thảo",
            phone_number="0983101112",
            cccd_number="001195010112",
            address="64 Phạm Ngọc Thạch, Đống Đa, Hà Nội",
        ),
    ]
    buyer_1 = _get_or_create_customer(
        session,
        key="b1",
        full_name="Cao Thành Đạt",
        phone_number="0902554433",
        cccd_number="001091554433",
        address="25 Hàng Bài, Hoàn Kiếm, Hà Nội",
        customer_type=CustomerType.BUYER,
    )
    buyer_2 = _get_or_create_customer(
        session,
        key="b2",
        full_name="Nguyễn Ngọc Mai",
        phone_number="0979665544",
        cccd_number="001196665544",
        address="190 Đội Cấn, Ba Đình, Hà Nội",
        customer_type=CustomerType.BUYER,
    )

    now = datetime(2026, 12, 7, 9, 0, 0)
    four_angles = (ImageType.FRONT, ImageType.BACK, ImageType.LEFT_EDGE, ImageType.RIGHT_EDGE)

    specs = [
        # 1. PENDING_INSPECTION - Đủ 4 ảnh
        {
            "code": "REC-DEMO-0001",
            "model_id": "mdl-apple-ip15pm-256",
            "model_label": "iPhone 15 Pro Max",
            "seller": sellers[0],
            "imei_1": "358100000001001",
            "imei_2": "358100000001002",
            "serial": "F2L15PM001VN",
            "color": "Titan tự nhiên",
            "status": DeviceStatus.PENDING_INSPECTION,
            "angles": four_angles,
            "offset_hours": -1,
            "note": "Khung Titan đẹp, kèm hộp gốc và cáp USB-C",
            "accessories": "Hộp gốc, cáp sạc USB-C",
        },
        # 2. PENDING_INSPECTION - Thiếu ảnh (chỉ 2/4 góc để hiển thị cảnh báo)
        {
            "code": "REC-DEMO-0002",
            "model_id": "mdl-xiaomi-14-256",
            "model_label": "Xiaomi 14",
            "seller": sellers[1],
            "imei_1": "358100000002001",
            "imei_2": None,
            "serial": "XM14VN002A",
            "color": "Xanh ngọc bích",
            "status": DeviceStatus.PENDING_INSPECTION,
            "angles": (ImageType.FRONT, ImageType.BACK),
            "offset_hours": -2,
            "note": "Mặt lưng sáng đẹp, mới chụp mặt trước và sau tại quầy",
            "accessories": "Thân máy trần",
        },
        # 3. INSPECTING - Kỹ thuật viên đang kiểm định
        {
            "code": "REC-DEMO-0003",
            "model_id": "mdl-samsung-s23u-256",
            "model_label": "Galaxy S23 Ultra",
            "seller": sellers[2],
            "imei_1": "358100000003001",
            "imei_2": "358100000003002",
            "serial": "R5CW003S23U",
            "color": "Kem",
            "status": DeviceStatus.INSPECTING,
            "angles": four_angles,
            "offset_hours": -3,
            "note": "Bút S-Pen hoạt động đầy đủ, xước dăm nhẹ viền dưới",
            "accessories": "Bút S-Pen theo máy",
        },
        # 4. WAITING_APPROVAL - Cần duyệt thay Pin (Hạng B 84/100)
        {
            "code": "REC-DEMO-0004",
            "model_id": "mdl-apple-ip14pro-256",
            "model_label": "iPhone 14 Pro",
            "seller": sellers[3],
            "imei_1": "358100000004001",
            "imei_2": None,
            "serial": "F2L14P004VN",
            "color": "Tím đậm",
            "status": DeviceStatus.WAITING_APPROVAL,
            "angles": four_angles,
            "offset_hours": -5,
            "note": "Pin báo bảo trì 74%, ngoại hình giữ gìn kỹ",
            "accessories": "Thân máy trần, ốp trong",
            "inspection": {
                "score": 84,
                "grade": OverallGrade.B,
                "replacement_cost": Decimal("1250000.00"),
                "suggested_price": Decimal("13870000.00"),
                "final_price": None,
                "seller_agreed": True,
                "locked": False,
                "overrides": {
                    "CK02": (InspectionResultStatus.DEGRADED, 4, None, "Xước nhẹ viền khung"),
                    "CK08": (
                        InspectionResultStatus.FAIL_REPLACE,
                        12,
                        parts_by_code["BAT-IP14P-01"].part_id,
                        "Pin chai 74%, đề xuất thay pin mới",
                    ),
                },
            },
        },
        # 5. WAITING_APPROVAL - Không cần thay linh kiện (sẵn sàng khóa thẳng Hạng A)
        {
            "code": "REC-DEMO-0005",
            "model_id": "mdl-apple-ipadair5-64",
            "model_label": "iPad Air 5",
            "seller": sellers[4],
            "imei_1": "358100000005001",
            "imei_2": None,
            "serial": "DMP5AIR005VN",
            "color": "Xám không gian",
            "status": DeviceStatus.WAITING_APPROVAL,
            "angles": four_angles,
            "offset_hours": -6,
            "note": "Máy rất mới, pin 96%, nguyên bản 100%",
            "accessories": "Hộp gốc, củ cáp 20W",
            "inspection": {
                "score": 95,
                "grade": OverallGrade.A,
                "replacement_cost": Decimal("0.00"),
                "suggested_price": Decimal("13775000.00"),
                "final_price": None,
                "seller_agreed": True,
                "locked": False,
                "overrides": {
                    "CK01": (InspectionResultStatus.DEGRADED, 5, None, "Xước mảnh lưng sau 2mm"),
                },
            },
        },
        # 6. REFURBISHING - Đã xuất pin, KTV đang lắp đặt
        {
            "code": "REC-DEMO-0006",
            "model_id": "mdl-samsung-s23u-256",
            "model_label": "Galaxy S23 Ultra",
            "seller": sellers[5],
            "imei_1": "358100000006001",
            "imei_2": "358100000006002",
            "serial": "R5CW006S23U",
            "color": "Đen Phantom",
            "status": DeviceStatus.REFURBISHING,
            "angles": four_angles,
            "offset_hours": -8,
            "note": "Pin sụt nhanh, đã duyệt xuất kho pin chính hãng",
            "accessories": "Bút S-Pen, cáp sạc nhanh",
            "inspection": {
                "score": 85,
                "grade": OverallGrade.B,
                "replacement_cost": Decimal("1150000.00"),
                "suggested_price": Decimal("14575000.00"),
                "final_price": None,
                "seller_agreed": True,
                "locked": False,
                "overrides": {
                    "CK01": (InspectionResultStatus.DEGRADED, 3, None, "Phẩy nhẹ cạnh góc"),
                    "CK08": (
                        InspectionResultStatus.FAIL_REPLACE,
                        12,
                        parts_by_code["BAT-S23U-01"].part_id,
                        "Pin xuống 76%, đã duyệt thay pin mới",
                    ),
                },
                "replacements": [
                    ("BAT-S23U-01", "CK08", False),
                ],
            },
        },
        # 7. LOCKED - 96/100 Hạng B (đã thay 1 pin — minh họa trực quan quy tắc BR-03)
        {
            "code": "REC-DEMO-0007",
            "model_id": "mdl-apple-ip14pro-256",
            "model_label": "iPhone 14 Pro",
            "seller": sellers[6],
            "imei_1": "358100000007001",
            "imei_2": "358100000007002",
            "serial": "F2L14P007VN",
            "color": "Đen không gian",
            "status": DeviceStatus.LOCKED,
            "angles": four_angles,
            "offset_hours": -10,
            "note": "Ngoại hình 98%, đã thay pin mới đạt chuẩn 100%, chờ dán tem QR",
            "accessories": "Thân máy trần",
            "qr_token": _stable_qr_token("REC-DEMO-0007"),
            "inspection": {
                "score": 96,
                "grade": OverallGrade.B,
                "replacement_cost": Decimal("1250000.00"),
                "suggested_price": Decimal("14990000.00"),
                "final_price": Decimal("17200000.00"),
                "seller_agreed": True,
                "locked": True,
                "overrides": {
                    "CK02": (InspectionResultStatus.DEGRADED, 4, None, "Xước mảnh khung viền"),
                    "CK08": (
                        InspectionResultStatus.PASS,
                        0,
                        parts_by_code["BAT-IP14P-01"].part_id,
                        "Đã thay pin chính hãng mới 100%, hoàn điểm",
                    ),
                },
                "replacements": [
                    ("BAT-IP14P-01", "CK08", True),
                ],
            },
        },
        # 8. LOCKED - 96/100 Hạng A (nguyên bản 0 linh kiện — đối chiếu trực tiếp với #7)
        {
            "code": "REC-DEMO-0008",
            "model_id": "mdl-samsung-s23u-256",
            "model_label": "Galaxy S23 Ultra",
            "seller": sellers[7],
            "imei_1": "358100000008001",
            "imei_2": None,
            "serial": "R5CW008S23U",
            "color": "Xanh Botanic",
            "status": DeviceStatus.LOCKED,
            "angles": four_angles,
            "offset_hours": -12,
            "note": "Nguyên bản 100%, pin 94%, đã chốt giá chờ dán tem QR",
            "accessories": "Hộp gốc, bút S-Pen",
            "qr_token": _stable_qr_token("REC-DEMO-0008"),
            "inspection": {
                "score": 96,
                "grade": OverallGrade.A,
                "replacement_cost": Decimal("0.00"),
                "suggested_price": Decimal("17760000.00"),
                "final_price": Decimal("19490000.00"),
                "seller_agreed": True,
                "locked": True,
                "overrides": {
                    "CK01": (InspectionResultStatus.DEGRADED, 4, None, "Chấm sơn li ti cạnh viền"),
                },
            },
        },
        # 9. READY_FOR_SALE - Hạng A nguyên bản đã dán tem QR
        {
            "code": "REC-DEMO-0009",
            "model_id": "mdl-apple-ip15pm-256",
            "model_label": "iPhone 15 Pro Max",
            "seller": sellers[8],
            "imei_1": "358100000009001",
            "imei_2": "358100000009002",
            "serial": "F2L15PM009VN",
            "color": "Titan xanh",
            "status": DeviceStatus.READY_FOR_SALE,
            "angles": four_angles,
            "offset_hours": -18,
            "note": "Máy tuyển nguyên zin, pin 95%, đã dán tem QR trưng bày tủ kính",
            "accessories": "Hộp gốc, cáp zin",
            "qr_token": _stable_qr_token("REC-DEMO-0009"),
            "inspection": {
                "score": 94,
                "grade": OverallGrade.A,
                "replacement_cost": Decimal("0.00"),
                "suggested_price": Decimal("23030000.00"),
                "final_price": Decimal("24990000.00"),
                "seller_agreed": True,
                "locked": True,
                "overrides": {
                    "CK01": (InspectionResultStatus.DEGRADED, 3, None, "Xước nhẹ cạnh camera"),
                    "CK08": (InspectionResultStatus.DEGRADED, 3, None, "Pin còn 95%"),
                },
            },
        },
        # 10. READY_FOR_SALE - Hạng C 71/100 (thay cụm chân sạc)
        {
            "code": "REC-DEMO-0010",
            "model_id": "mdl-xiaomi-14-256",
            "model_label": "Xiaomi 14",
            "seller": sellers[9],
            "imei_1": "358100000010001",
            "imei_2": None,
            "serial": "XM14VN010C",
            "color": "Đen mờ",
            "status": DeviceStatus.READY_FOR_SALE,
            "angles": four_angles,
            "offset_hours": -22,
            "note": "Viền trầy nhiều, đã thay cụm chân sạc USB-C chính hãng",
            "accessories": "Thân máy trần",
            "qr_token": _stable_qr_token("REC-DEMO-0010"),
            "inspection": {
                "score": 71,
                "grade": OverallGrade.C,
                "replacement_cost": Decimal("680000.00"),
                "suggested_price": Decimal("9118000.00"),
                "final_price": Decimal("10490000.00"),
                "seller_agreed": True,
                "locked": True,
                "overrides": {
                    "CK01": (InspectionResultStatus.DEGRADED, 8, None, "Cấn góc trên phải"),
                    "CK02": (InspectionResultStatus.DEGRADED, 8, None, "Xước nhiều viền khung"),
                    "CK04": (InspectionResultStatus.DEGRADED, 7, None, "Xước dăm màn hình"),
                    "CK08": (InspectionResultStatus.DEGRADED, 6, None, "Pin 83%"),
                    "CK14": (
                        InspectionResultStatus.PASS,
                        0,
                        parts_by_code["CHG-S23U-01"].part_id,
                        "Đã thay cụm cổng sạc USB-C mới",
                    ),
                },
                "replacements": [
                    ("CHG-S23U-01", "CK14", True),
                ],
            },
        },
        # 11. SOLD - Đã bán lẻ kèm bảo hành 12 tháng
        {
            "code": "REC-DEMO-0011",
            "model_id": "mdl-apple-ipadair5-64",
            "model_label": "iPad Air 5",
            "seller": sellers[0],
            "imei_1": "358100000011001",
            "imei_2": None,
            "serial": "DMP5AIR011VN",
            "color": "Ánh sao",
            "status": DeviceStatus.SOLD,
            "angles": four_angles,
            "offset_hours": -36,
            "note": "Đã xuất bán cho khách lẻ kèm bảo hành điện tử 12 tháng",
            "accessories": "Hộp gốc, sạc cáp Apple",
            "qr_token": _stable_qr_token("REC-DEMO-0011"),
            "inspection": {
                "score": 92,
                "grade": OverallGrade.A,
                "replacement_cost": Decimal("0.00"),
                "suggested_price": Decimal("13340000.00"),
                "final_price": Decimal("14790000.00"),
                "seller_agreed": True,
                "locked": True,
                "overrides": {
                    "CK01": (InspectionResultStatus.DEGRADED, 4, None, "Xước nhẹ mặt lưng"),
                    "CK08": (InspectionResultStatus.DEGRADED, 4, None, "Pin còn 92%"),
                },
            },
            "sale": {
                "invoice_code": "INV-DEMO-0011",
                "buyer": buyer_1,
                "sale_price": Decimal("14790000.00"),
                "warranty_months": 12,
                "payment_method": PaymentMethod.BANK_TRANSFER,
            },
        },
        # 12. IN_WARRANTY - Đang bảo hành (badge Indigo trầm)
        {
            "code": "REC-DEMO-0012",
            "model_id": "mdl-apple-ip15pm-256",
            "model_label": "iPhone 15 Pro Max",
            "seller": sellers[2],
            "imei_1": "358100000012001",
            "imei_2": "358100000012002",
            "serial": "F2L15PM012VN",
            "color": "Titan trắng",
            "status": DeviceStatus.IN_WARRANTY,
            "angles": four_angles,
            "offset_hours": -48,
            "note": "Khách gửi bảo hành kiểm tra loa ngoài rè nhẹ",
            "accessories": "Thân máy trần",
            "qr_token": _stable_qr_token("REC-DEMO-0012"),
            "inspection": {
                "score": 86,
                "grade": OverallGrade.B,
                "replacement_cost": Decimal("0.00"),
                "suggested_price": Decimal("21070000.00"),
                "final_price": Decimal("22990000.00"),
                "seller_agreed": True,
                "locked": True,
                "overrides": {
                    "CK01": (InspectionResultStatus.DEGRADED, 6, None, "Xước cạnh trên"),
                    "CK08": (InspectionResultStatus.DEGRADED, 8, None, "Pin còn 87%"),
                },
            },
            "sale": {
                "invoice_code": "INV-DEMO-0012",
                "buyer": buyer_2,
                "sale_price": Decimal("22990000.00"),
                "warranty_months": 6,
                "payment_method": PaymentMethod.CARD,
            },
            "warranty": {
                "ticket_code": "WT-DEMO-0012",
                "issue": "Loa ngoài có tiếng rè nhẹ khi mở âm lượng trên 80%",
                "status": WarrantyTicketStatus.DIAGNOSING,
            },
        },
        # 13. RETURNED_TO_SELLER - Loại ở Cổng 1 (Không đạt)
        {
            "code": "REC-DEMO-0013",
            "model_id": "mdl-xiaomi-14-256",
            "model_label": "Xiaomi 14",
            "seller": sellers[4],
            "imei_1": "358100000013001",
            "imei_2": None,
            "serial": "XM14VN013R",
            "color": "Trắng ngọc",
            "status": DeviceStatus.RETURNED_TO_SELLER,
            "angles": four_angles,
            "offset_hours": -52,
            "note": "Phát hiện khóa tài khoản bảo mật chưa thoát, đã hoàn trả khách tại quầy",
            "accessories": "Thân máy trần",
            "inspection": {
                "score": 42,
                "grade": OverallGrade.REJECTED,
                "replacement_cost": Decimal("0.00"),
                "suggested_price": None,
                "final_price": None,
                "seller_agreed": None,
                "locked": False,
                "overrides": {
                    "CK04": (InspectionResultStatus.DEGRADED, 18, None, "Ám màn hình nặng"),
                    "CK25": (
                        InspectionResultStatus.FAIL_REPLACE,
                        40,
                        None,
                        "Tài khoản bảo mật/MDM chưa gỡ bỏ",
                    ),
                },
            },
        },
    ]

    created = 0
    skipped = 0

    for spec in specs:
        existing = session.scalar(select(Device).where(Device.receipt_code == spec["code"]))
        if existing is not None:
            skipped += 1
            continue

        created_at = now + timedelta(hours=spec["offset_hours"])
        device_id = _stable_id(f"device:{spec['code']}")
        device = Device(
            device_id=device_id,
            receipt_code=spec["code"],
            model_id=spec["model_id"],
            seller_id=spec["seller"].customer_id,
            received_by=sales_user.user_id,
            imei_1=spec["imei_1"],
            imei_2=spec["imei_2"],
            serial_number=spec["serial"],
            color=spec["color"],
            accessories_note=spec["accessories"],
            initial_condition_note=spec["note"],
            qr_code=spec.get("qr_token"),
            specs_json={"ram": "8GB", "sim_type": "2 SIM (Nano + eSIM)"},
            status=spec["status"].value,
            created_at=created_at,
            updated_at=created_at + timedelta(hours=1),
        )
        session.add(device)
        session.flush()

        session.add(
            AuditLog(
                log_id=generate_uuid_str(),
                actor_id=sales_user.user_id,
                action="DEVICE_RECEIVE",
                entity_name="devices",
                entity_id=device_id,
                payload_json={"receipt_code": spec["code"], "imei_1": spec["imei_1"]},
                created_at=created_at,
            )
        )

        for idx, angle in enumerate(spec["angles"]):
            img_url = _write_demo_image(device_id, angle, spec["model_label"])
            session.add(
                DeviceImage(
                    image_id=generate_uuid_str(),
                    device_id=device_id,
                    image_type=angle.value,
                    image_url=img_url,
                    uploaded_by=sales_user.user_id,
                    created_at=created_at + timedelta(minutes=5 + idx),
                )
            )

        if spec["status"] != DeviceStatus.PENDING_INSPECTION:
            session.add(
                AuditLog(
                    log_id=generate_uuid_str(),
                    actor_id=tech_user.user_id,
                    action="START_INSPECTION",
                    entity_name="devices",
                    entity_id=device_id,
                    payload_json={"from_status": "PENDING_INSPECTION", "to_status": "INSPECTING"},
                    created_at=created_at + timedelta(minutes=25),
                )
            )

        insp_spec = spec.get("inspection")
        if insp_spec:
            rec_id = _stable_id(f"record:{spec['code']}")
            record = InspectionRecord(
                record_id=rec_id,
                device_id=device_id,
                technician_id=tech_user.user_id,
                approved_by=admin_user.user_id if insp_spec["locked"] else None,
                overall_score=insp_spec["score"],
                overall_grade=insp_spec["grade"].value,
                total_replacement_cost=insp_spec["replacement_cost"],
                suggested_price=insp_spec["suggested_price"],
                final_retail_price=insp_spec["final_price"],
                seller_agreed=insp_spec["seller_agreed"],
                is_locked=False,
                created_at=created_at + timedelta(minutes=45),
            )
            session.add(record)
            session.flush()

            _add_25_details(
                session,
                record_id=rec_id,
                criteria_list=criteria_list,
                overrides=insp_spec["overrides"],
            )

            for part_code, crit_id, is_done in insp_spec.get("replacements", []):
                part = parts_by_code[part_code]
                session.add(
                    ReplacementHistory(
                        replacement_id=generate_uuid_str(),
                        device_id=device_id,
                        record_id=rec_id,
                        part_id=part.part_id,
                        criteria_id=crit_id,
                        quantity=1,
                        unit_cost_snapshot=part.unit_price,
                        approved_by=admin_user.user_id,
                        replaced_by=tech_user.user_id if is_done else None,
                        replaced_at=created_at + timedelta(hours=1, minutes=15),
                    )
                )

            session.flush()

            if insp_spec["locked"]:
                record.is_locked = True
                record.locked_at = created_at + timedelta(hours=1, minutes=45)
                session.flush()

            if spec["status"] in (
                DeviceStatus.READY_FOR_SALE,
                DeviceStatus.SOLD,
                DeviceStatus.IN_WARRANTY,
            ):
                session.add(
                    AuditLog(
                        log_id=generate_uuid_str(),
                        actor_id=sales_user.user_id,
                        action="DEVICE_MARK_READY",
                        entity_name="devices",
                        entity_id=device_id,
                        payload_json={"receipt_code": spec["code"]},
                        created_at=created_at + timedelta(hours=2),
                    )
                )

        sale_spec = spec.get("sale")
        if sale_spec:
            inv_id = _stable_id(f"invoice:{spec['code']}")
            sold_at = created_at + timedelta(hours=4)
            start_d = sold_at.date()
            end_d = date(
                start_d.year + (start_d.month + sale_spec["warranty_months"] - 1) // 12,
                ((start_d.month + sale_spec["warranty_months"] - 1) % 12) + 1,
                min(start_d.day, 28),
            )
            session.add(
                SalesInvoice(
                    invoice_id=inv_id,
                    invoice_code=sale_spec["invoice_code"],
                    device_id=device_id,
                    buyer_id=sale_spec["buyer"].customer_id,
                    salesperson_id=sales_user.user_id,
                    sale_price=sale_spec["sale_price"],
                    payment_method=sale_spec["payment_method"].value,
                    warranty_months=sale_spec["warranty_months"],
                    warranty_start_date=start_d,
                    warranty_end_date=end_d,
                    sold_at=sold_at,
                )
            )
            session.flush()

            wt_spec = spec.get("warranty")
            if wt_spec:
                session.add(
                    WarrantyTicket(
                        ticket_id=_stable_id(f"warranty:{spec['code']}"),
                        ticket_code=wt_spec["ticket_code"],
                        device_id=device_id,
                        invoice_id=inv_id,
                        received_by=sales_user.user_id,
                        technician_id=tech_user.user_id,
                        issue_description=wt_spec["issue"],
                        ticket_status=wt_spec["status"].value,
                        created_at=sold_at + timedelta(hours=12),
                    )
                )

        created += 1

    session.commit()
    return created, skipped


def main() -> None:
    setup_logging()
    with SessionLocal() as session:
        seed_base_data(session)
        seed_early_inventory_data(session)
        created, skipped = seed_demo_devices(session)
    logger.info("Seed demo devices hoàn tất: +%d mới, %d đã tồn tại.", created, skipped)
    print(f"Seed demo devices hoàn tất: +{created} mới, {skipped} đã tồn tại.")


if __name__ == "__main__":
    main()
