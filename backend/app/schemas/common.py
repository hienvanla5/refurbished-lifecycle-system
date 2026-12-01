from typing import Any

from pydantic import BaseModel, Field


class ApiResponse[T](BaseModel):
    """JSON Envelope chuẩn 4 trường cho phản hồi thành công (Mục 3.3.1)."""

    success: bool = True
    code: int = 200
    message: str = "Thành công"
    data: T | None = None


class ErrorDetail(BaseModel):
    """Chi tiết từng lỗi validation hoặc lỗi nghiệp vụ."""

    field: str | None = None
    message: str
    type: str | None = None


class ErrorResponse(BaseModel):
    """JSON Envelope chuẩn 4 trường cho phản hồi lỗi theo Bảng 3.7."""

    success: bool = False
    code: int
    message: str
    errors: list[ErrorDetail] | list[dict[str, Any]] | dict[str, Any] = Field(
        default_factory=list
    )


class HealthPayload(BaseModel):
    """Payload trạng thái hoạt động của Backend API."""

    status: str
    app_name: str
    environment: str
    version: str
    database: str = "not_checked"


def success_response[T](
    data: T | None = None,
    message: str = "Thành công",
    code: int = 200,
) -> ApiResponse[T]:
    """Đóng gói dữ liệu trả về thành ApiResponse chuẩn 4 trường."""
    return ApiResponse(success=True, code=code, message=message, data=data)


def error_envelope(
    code: int,
    message: str,
    errors: list[dict[str, Any]] | dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Tạo dictionary chuẩn 4 trường cho phản hồi lỗi JSON."""
    return {
        "success": False,
        "code": code,
        "message": message,
        "errors": [] if errors is None else errors,
    }
