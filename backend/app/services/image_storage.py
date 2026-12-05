import re
from dataclasses import dataclass
from pathlib import Path
from uuid import uuid4

from fastapi import UploadFile

from app.core.config import settings
from app.core.exceptions import UnprocessableEntityError
from app.models.enums import ImageType

MAX_UPLOAD_IMAGE_BYTES = 10 * 1024 * 1024  # 10 MB

_SAFE_SEGMENT_RE = re.compile(r"[^A-Za-z0-9_-]")


@dataclass(frozen=True)
class SavedImageFile:
    """Thông tin tệp ảnh đã kiểm tra và lưu an toàn trong thư mục uploads."""

    absolute_path: Path
    image_url: str
    size_bytes: int
    content_type: str


class ImageStorageService:
    """Dịch vụ kiểm tra magic bytes, chống path traversal và lưu ảnh vào UPLOAD_DIR."""

    @staticmethod
    def _detect_image_format(data: bytes) -> tuple[str, str] | None:
        if data.startswith(b"\xff\xd8\xff"):
            return "jpg", "image/jpeg"
        if data.startswith(b"\x89PNG\r\n\x1a\n"):
            return "png", "image/png"
        if len(data) >= 12 and data[:4] == b"RIFF" and data[8:12] == b"WEBP":
            return "webp", "image/webp"
        return None

    @staticmethod
    def _sanitize_device_dir(device_id: str) -> str:
        sanitized = _SAFE_SEGMENT_RE.sub("", device_id)
        if not sanitized:
            raise UnprocessableEntityError(
                "Mã thiết bị không hợp lệ để tạo thư mục lưu ảnh",
                errors=[
                    {
                        "field": "device_id",
                        "message": "device_id không chứa ký tự hợp lệ",
                        "type": "invalid_device_id",
                    }
                ],
            )
        return sanitized

    @classmethod
    def save_device_image(
        cls,
        *,
        device_id: str,
        image_type: ImageType,
        upload_file: UploadFile,
    ) -> SavedImageFile:
        """Đọc stream upload (tối đa 10MB), kiểm tra chữ ký ảnh và ghi ra ổ đĩa."""
        upload_file.file.seek(0)
        raw_bytes = upload_file.file.read(MAX_UPLOAD_IMAGE_BYTES + 1)
        if not raw_bytes:
            raise UnprocessableEntityError(
                "Tệp ảnh tải lên không được để trống",
                errors=[
                    {
                        "field": "file",
                        "message": "Dung lượng tệp bằng 0 byte",
                        "type": "empty_file",
                    }
                ],
            )
        if len(raw_bytes) > MAX_UPLOAD_IMAGE_BYTES:
            raise UnprocessableEntityError(
                "Kích thước tệp ảnh vượt quá giới hạn 10MB",
                errors=[
                    {
                        "field": "file",
                        "message": "Dung lượng ảnh tối đa cho phép là 10MB",
                        "type": "file_too_large",
                    }
                ],
            )

        detected = cls._detect_image_format(raw_bytes)
        if detected is None:
            raise UnprocessableEntityError(
                "Tệp tải lên không phải ảnh JPG, PNG hoặc WEBP hợp lệ",
                errors=[
                    {
                        "field": "file",
                        "message": "Chữ ký tệp không khớp định dạng ảnh hỗ trợ",
                        "type": "invalid_image_signature",
                    }
                ],
            )

        ext, detected_mime = detected
        subfolder = "defects" if image_type == ImageType.INSPECTION_DEFECT else "devices"
        safe_device_dir = cls._sanitize_device_dir(device_id)
        filename = f"{image_type.value.lower()}_{uuid4().hex[:12]}.{ext}"
        rel_path = Path(subfolder) / safe_device_dir / filename

        upload_root = settings.upload_path.resolve()
        target_path = (upload_root / rel_path).resolve()
        if not target_path.is_relative_to(upload_root):
            raise UnprocessableEntityError("Đường dẫn lưu ảnh không hợp lệ")

        target_path.parent.mkdir(parents=True, exist_ok=True)
        target_path.write_bytes(raw_bytes)

        return SavedImageFile(
            absolute_path=target_path,
            image_url=f"/uploads/{rel_path.as_posix()}",
            size_bytes=len(raw_bytes),
            content_type=detected_mime,
        )

    @staticmethod
    def delete_quietly(file_path: Path | None) -> None:
        """Xóa tệp ảnh dự phòng khi giao dịch CSDL bị rollback."""
        if file_path is not None:
            file_path.unlink(missing_ok=True)
