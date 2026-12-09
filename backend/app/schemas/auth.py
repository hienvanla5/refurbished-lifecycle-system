from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app.models.enums import UserRole

ClientPlatform = Literal["WEB", "ANDROID"]


class LoginRequest(BaseModel):
    """Payload đăng nhập vào hệ thống bằng username & mật khẩu."""

    username: str = Field(
        min_length=1,
        max_length=50,
        examples=["admin"],
        description="Tên đăng nhập tài khoản nhân sự",
    )
    password: str = Field(
        min_length=1,
        max_length=72,
        examples=["Admin@123"],
        description="Mật khẩu đăng nhập",
    )
    client_platform: ClientPlatform | None = Field(
        default=None,
        description="Tùy chọn định danh nền tảng (WEB / ANDROID) để kiểm tra phân quyền đăng nhập",
    )


class AuthenticatedUserPayload(BaseModel):
    """Thông tin nhân sự hiện hành trả về qua /auth/login và /auth/me (không chứa password_hash)."""

    model_config = ConfigDict(from_attributes=True)

    user_id: str
    username: str
    full_name: str
    role: UserRole
    is_active: bool
    is_root_admin: bool = Field(
        default=False,
        description="Đánh dấu tài khoản Quản trị gốc có thẩm quyền quản lý các Quản trị viên khác",
    )


class LoginTokenPayload(BaseModel):
    """Payload dữ liệu đăng nhập trả về trong ApiResponse.data."""

    access_token: str
    token_type: str = "bearer"
    expires_in: int = Field(description="Thời hạn hiệu lực token tính bằng giây")
    user: AuthenticatedUserPayload
