import re
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.models.enums import UserRole

USERNAME_PATTERN = re.compile(r"^[A-Za-z0-9._-]{3,50}$")
MIN_PASSWORD_LENGTH = 8
MAX_PASSWORD_BYTES = 72


def _validate_clean_full_name(value: str) -> str:
    cleaned = value.strip()
    if len(cleaned) < 2:
        raise ValueError("Họ tên nhân sự phải có ít nhất 2 ký tự")
    if len(cleaned) > 100:
        raise ValueError("Họ tên nhân sự tối đa 100 ký tự")
    return cleaned


def _validate_clean_password(value: str) -> str:
    if not value or not value.strip():
        raise ValueError("Mật khẩu không được để trống hoặc chỉ gồm khoảng trắng")
    if len(value) < MIN_PASSWORD_LENGTH:
        raise ValueError(f"Mật khẩu phải có ít nhất {MIN_PASSWORD_LENGTH} ký tự")
    if len(value.encode("utf-8")) > MAX_PASSWORD_BYTES:
        raise ValueError("Mật khẩu vượt quá giới hạn 72 byte của bcrypt")
    return value


class UserItemPayload(BaseModel):
    """Thông tin tài khoản nhân sự trả về cho Admin (tuyệt đối không chứa password_hash)."""

    model_config = ConfigDict(from_attributes=True)

    user_id: str
    username: str
    full_name: str
    role: UserRole
    is_active: bool
    is_root_admin: bool = Field(
        default=False,
        description="Tài khoản Quản trị gốc được bảo vệ (Protected Root Owner)",
    )
    created_at: datetime


class UserListPayload(BaseModel):
    """Danh sách phân trang tài khoản nhân sự kèm thống kê nhanh trạng thái và vai trò."""

    items: list[UserItemPayload]
    total: int
    all_total: int
    page: int
    page_size: int
    total_pages: int
    active_count: int
    inactive_count: int
    role_counts: dict[str, int]


class UserCreateRequest(BaseModel):
    """Payload tạo tài khoản nhân sự mới (chỉ ADMIN)."""

    username: str = Field(
        min_length=3,
        max_length=50,
        examples=["sales_linh"],
        description="Tên đăng nhập duy nhất (3–50 ký tự gồm chữ, số, '.', '_', '-')",
    )
    full_name: str = Field(
        min_length=2,
        max_length=100,
        examples=["Nguyễn Thùy Linh"],
        description="Họ và tên đầy đủ của nhân sự",
    )
    password: str = Field(
        min_length=MIN_PASSWORD_LENGTH,
        max_length=MAX_PASSWORD_BYTES,
        examples=["Sales@2026"],
        description="Mật khẩu khởi tạo tối thiểu 8 ký tự (băm bcrypt phía server)",
    )
    role: UserRole = Field(
        examples=[UserRole.SALESPERSON],
        description="Vai trò RBAC (ADMIN, SALESPERSON, TECHNICIAN)",
    )
    is_active: bool = Field(
        default=True,
        description="Trạng thái kích hoạt ngay sau khi tạo tài khoản",
    )

    @field_validator("username")
    @classmethod
    def validate_username(cls, value: str) -> str:
        cleaned = value.strip()
        if not USERNAME_PATTERN.fullmatch(cleaned):
            raise ValueError(
                "Tên đăng nhập phải dài 3–50 ký tự và chỉ chứa chữ không dấu, số, '.', '_', '-'"
            )
        return cleaned

    @field_validator("full_name")
    @classmethod
    def validate_full_name(cls, value: str) -> str:
        return _validate_clean_full_name(value)

    @field_validator("password")
    @classmethod
    def validate_password(cls, value: str) -> str:
        return _validate_clean_password(value)


class UserUpdateRequest(BaseModel):
    """Payload cập nhật thông tin, vai trò, khóa/mở khóa hoặc đặt lại mật khẩu nhân sự."""

    full_name: str | None = Field(
        default=None,
        min_length=2,
        max_length=100,
        examples=["Nguyễn Thùy Linh"],
        description="Họ và tên nhân sự mới",
    )
    role: UserRole | None = Field(
        default=None,
        examples=[UserRole.TECHNICIAN],
        description="Vai trò RBAC mới (ADMIN, SALESPERSON, TECHNICIAN)",
    )
    is_active: bool | None = Field(
        default=None,
        examples=[False],
        description="Trạng thái hoạt động (false để khóa tài khoản, true để mở khóa)",
    )
    new_password: str | None = Field(
        default=None,
        min_length=MIN_PASSWORD_LENGTH,
        max_length=MAX_PASSWORD_BYTES,
        examples=["Reset@2026"],
        description="Đặt lại mật khẩu mới cho nhân sự (tối thiểu 8 ký tự, tùy chọn)",
    )

    @field_validator("full_name")
    @classmethod
    def validate_full_name(cls, value: str | None) -> str | None:
        if value is None:
            return None
        return _validate_clean_full_name(value)

    @field_validator("new_password")
    @classmethod
    def validate_new_password(cls, value: str | None) -> str | None:
        if value is None:
            return None
        return _validate_clean_password(value)

    @model_validator(mode="after")
    def validate_at_least_one_field(self) -> "UserUpdateRequest":
        if (
            self.full_name is None
            and self.role is None
            and self.is_active is None
            and self.new_password is None
        ):
            raise ValueError("Cần cung cấp ít nhất một trường cần cập nhật")
        return self
