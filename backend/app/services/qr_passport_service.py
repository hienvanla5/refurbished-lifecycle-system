import re
import secrets

from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.exceptions import ConflictError
from app.models import Device
from app.repositories import DeviceRepository

QR_TOKEN_BYTE_LENGTH = 32
QR_TOKEN_HEX_LENGTH = QR_TOKEN_BYTE_LENGTH * 2
QR_TOKEN_PATTERN = re.compile(r"^[0-9a-f]{64}$")
MAX_QR_TOKEN_GENERATION_ATTEMPTS = 5


class QRPassportService:
    """Dịch vụ sinh token QR Passport 64 ký tự ngẫu nhiên an toàn mật mã (BR-06, BE-024)."""

    @staticmethod
    def generate_token() -> str:
        """Sinh token 64 ký tự hex (256-bit entropy) dùng secrets.token_hex(32)."""
        return secrets.token_hex(QR_TOKEN_BYTE_LENGTH)

    @staticmethod
    def is_valid_token_format(token: str | None) -> bool:
        """Kiểm tra token QR có đúng định dạng 64 ký tự hex chữ thường hay không."""
        return bool(token is not None and QR_TOKEN_PATTERN.fullmatch(token))

    @staticmethod
    def build_public_trace_url(qr_code: str) -> str:
        """Dựng đường dẫn trang Hộ chiếu Sản phẩm Số công khai (/trace/{qr_code})."""
        base = settings.PUBLIC_TRACE_BASE_URL.rstrip("/")
        return f"{base}/{qr_code}"

    @classmethod
    def assign_unique_token(cls, session: Session, device: Device) -> str:
        """Gán token QR 64 ký tự duy nhất cho thiết bị; giữ nguyên token nếu đã hợp lệ."""
        if cls.is_valid_token_format(device.qr_code):
            assert device.qr_code is not None
            return device.qr_code

        for _ in range(MAX_QR_TOKEN_GENERATION_ATTEMPTS):
            candidate = cls.generate_token()
            if not DeviceRepository.exists_by_qr_code(session, candidate):
                device.qr_code = candidate
                return candidate

        raise ConflictError(
            "Không thể khởi tạo mã QR Passport duy nhất sau nhiều lần thử; vui lòng thử lại",
            errors=[
                {
                    "field": "qr_code",
                    "message": "Xung đột sinh token QR 64 ký tự ngẫu nhiên (BR-06)",
                    "type": "qr_token_generation_conflict",
                }
            ],
        )
