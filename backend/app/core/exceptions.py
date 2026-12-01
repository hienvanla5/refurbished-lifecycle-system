from typing import Any

from fastapi import FastAPI, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.core.logging import get_logger
from app.schemas.common import error_envelope

logger = get_logger(__name__)

_DEFAULT_HTTP_MESSAGES: dict[int, str] = {
    status.HTTP_400_BAD_REQUEST: "Yêu cầu không hợp lệ",
    status.HTTP_401_UNAUTHORIZED: "Chưa xác thực hoặc token không hợp lệ",
    status.HTTP_403_FORBIDDEN: "Không có quyền thực hiện thao tác này",
    status.HTTP_404_NOT_FOUND: "Không tìm thấy tài nguyên yêu cầu",
    status.HTTP_405_METHOD_NOT_ALLOWED: "Phương thức HTTP không được hỗ trợ",
    status.HTTP_409_CONFLICT: "Xung đột trạng thái hoặc dữ liệu nghiệp vụ",
    status.HTTP_422_UNPROCESSABLE_CONTENT: "Dữ liệu đầu vào không hợp lệ",
    status.HTTP_503_SERVICE_UNAVAILABLE: "Dịch vụ tạm thời gián đoạn",
}


class AppException(Exception):
    """Ngoại lệ nền cho mọi lỗi nghiệp vụ theo Bộ mã HTTP Bảng 3.7."""

    error_type: str = "app_error"

    def __init__(
        self,
        status_code: int,
        message: str,
        errors: list[dict[str, Any]] | dict[str, Any] | None = None,
    ) -> None:
        self.status_code = status_code
        self.message = message
        self.errors = (
            [{"field": None, "message": message, "type": self.error_type}]
            if errors is None
            else errors
        )
        super().__init__(message)


class BadRequestError(AppException):
    error_type = "bad_request"

    def __init__(
        self,
        message: str = _DEFAULT_HTTP_MESSAGES[status.HTTP_400_BAD_REQUEST],
        errors: list[dict[str, Any]] | dict[str, Any] | None = None,
    ) -> None:
        super().__init__(status.HTTP_400_BAD_REQUEST, message, errors)


class UnauthorizedError(AppException):
    error_type = "unauthorized"

    def __init__(
        self,
        message: str = _DEFAULT_HTTP_MESSAGES[status.HTTP_401_UNAUTHORIZED],
        errors: list[dict[str, Any]] | dict[str, Any] | None = None,
    ) -> None:
        super().__init__(status.HTTP_401_UNAUTHORIZED, message, errors)


class ForbiddenError(AppException):
    error_type = "forbidden"

    def __init__(
        self,
        message: str = _DEFAULT_HTTP_MESSAGES[status.HTTP_403_FORBIDDEN],
        errors: list[dict[str, Any]] | dict[str, Any] | None = None,
    ) -> None:
        super().__init__(status.HTTP_403_FORBIDDEN, message, errors)


class NotFoundError(AppException):
    error_type = "not_found"

    def __init__(
        self,
        message: str = _DEFAULT_HTTP_MESSAGES[status.HTTP_404_NOT_FOUND],
        errors: list[dict[str, Any]] | dict[str, Any] | None = None,
    ) -> None:
        super().__init__(status.HTTP_404_NOT_FOUND, message, errors)


class ConflictError(AppException):
    error_type = "conflict"

    def __init__(
        self,
        message: str = _DEFAULT_HTTP_MESSAGES[status.HTTP_409_CONFLICT],
        errors: list[dict[str, Any]] | dict[str, Any] | None = None,
    ) -> None:
        super().__init__(status.HTTP_409_CONFLICT, message, errors)


class UnprocessableEntityError(AppException):
    error_type = "unprocessable_entity"

    def __init__(
        self,
        message: str = _DEFAULT_HTTP_MESSAGES[status.HTTP_422_UNPROCESSABLE_CONTENT],
        errors: list[dict[str, Any]] | dict[str, Any] | None = None,
    ) -> None:
        super().__init__(status.HTTP_422_UNPROCESSABLE_CONTENT, message, errors)


class ServiceUnavailableError(AppException):
    error_type = "service_unavailable"

    def __init__(
        self,
        message: str = _DEFAULT_HTTP_MESSAGES[status.HTTP_503_SERVICE_UNAVAILABLE],
        errors: list[dict[str, Any]] | dict[str, Any] | None = None,
    ) -> None:
        super().__init__(status.HTTP_503_SERVICE_UNAVAILABLE, message, errors)


async def app_exception_handler(_request: Request, exc: AppException) -> JSONResponse:
    """Xử lý AppException về JSON Envelope 4 trường."""
    return JSONResponse(
        status_code=exc.status_code,
        content=error_envelope(code=exc.status_code, message=exc.message, errors=exc.errors),
    )


async def validation_exception_handler(
    _request: Request, exc: RequestValidationError
) -> JSONResponse:
    """Chuẩn hóa lỗi validation Pydantic (HTTP 422) về JSON Envelope 4 trường."""
    formatted_errors: list[dict[str, Any]] = []
    for err in exc.errors():
        loc_parts = [str(part) for part in err.get("loc", ())]
        formatted_errors.append(
            {
                "field": ".".join(loc_parts) if loc_parts else None,
                "message": str(err.get("msg", "Dữ liệu không hợp lệ")),
                "type": str(err.get("type", "validation_error")),
            }
        )
    return JSONResponse(
        status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
        content=error_envelope(
            code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            message=_DEFAULT_HTTP_MESSAGES[status.HTTP_422_UNPROCESSABLE_CONTENT],
            errors=formatted_errors,
        ),
    )


async def http_exception_handler(
    _request: Request, exc: StarletteHTTPException
) -> JSONResponse:
    """Chuẩn hóa HTTPException của FastAPI/Starlette về JSON Envelope 4 trường."""
    default_message = _DEFAULT_HTTP_MESSAGES.get(exc.status_code, "Lỗi xử lý yêu cầu HTTP")
    detail = exc.detail

    if isinstance(detail, dict):
        message = str(detail.get("message") or default_message)
        errors = detail.get("errors")
        if errors is None:
            errors = [{"field": None, "message": message, "type": f"http_{exc.status_code}"}]
    elif isinstance(detail, list):
        message = default_message
        errors = detail
    else:
        message = str(detail) if detail else default_message
        errors = [{"field": None, "message": message, "type": f"http_{exc.status_code}"}]

    return JSONResponse(
        status_code=exc.status_code,
        content=error_envelope(code=exc.status_code, message=message, errors=errors),
        headers=exc.headers,
    )


async def unhandled_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    """Chặn rò rỉ stacktrace ra ngoài và ghi log chi tiết cho lỗi hệ thống nội bộ."""
    logger.exception("Unhandled error on %s %s: %s", request.method, request.url.path, exc)
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content=error_envelope(
            code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            message="Lỗi hệ thống nội bộ",
            errors=[{"field": None, "message": "Internal server error", "type": "internal_error"}],
        ),
    )


def register_exception_handlers(app: FastAPI) -> None:
    """Đăng ký toàn bộ Global Exception Handler cho ứng dụng FastAPI."""
    app.add_exception_handler(AppException, app_exception_handler)
    app.add_exception_handler(RequestValidationError, validation_exception_handler)
    app.add_exception_handler(StarletteHTTPException, http_exception_handler)
    app.add_exception_handler(Exception, unhandled_exception_handler)
