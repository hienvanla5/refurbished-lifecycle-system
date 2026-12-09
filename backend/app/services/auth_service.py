from sqlalchemy.orm import Session

from app.core.exceptions import ForbiddenError, UnauthorizedError
from app.core.security import (
    create_access_token,
    decode_access_token,
    is_root_admin_user,
    verify_password,
)
from app.models import User, UserRole
from app.repositories import UserRepository
from app.schemas.auth import AuthenticatedUserPayload, ClientPlatform, LoginTokenPayload

_PLATFORM_ALLOWED_ROLES: dict[str, set[str]] = {
    "WEB": {UserRole.ADMIN.value, UserRole.SALESPERSON.value},
    "ANDROID": {UserRole.TECHNICIAN.value},
}

_PLATFORM_DENIED_MESSAGES: dict[str, str] = {
    "WEB": "Tài khoản Kỹ thuật viên chỉ được phép đăng nhập trên ứng dụng Android",
    "ANDROID": "Ứng dụng Android chỉ dành riêng cho vai trò Kỹ thuật viên",
}


class AuthService:
    """Xử lý nghiệp vụ đăng nhập bcrypt, cấp/xác thực JWT và kiểm tra vai trò nền tảng."""

    @staticmethod
    def _ensure_user_active(user: User) -> None:
        if not user.is_active:
            raise ForbiddenError("Tài khoản nhân sự đã bị vô hiệu hóa")

    @staticmethod
    def _ensure_platform_allowed(role: str, client_platform: ClientPlatform | None) -> None:
        if client_platform is None:
            return
        allowed_roles = _PLATFORM_ALLOWED_ROLES.get(client_platform, set())
        if role not in allowed_roles:
            raise ForbiddenError(_PLATFORM_DENIED_MESSAGES[client_platform])

    @staticmethod
    def serialize_user(user: User) -> AuthenticatedUserPayload:
        """Chuẩn hóa thông tin tài khoản đăng nhập kèm cờ Quản trị gốc (is_root_admin)."""
        return AuthenticatedUserPayload(
            user_id=user.user_id,
            username=user.username,
            full_name=user.full_name,
            role=UserRole(user.role),
            is_active=user.is_active,
            is_root_admin=is_root_admin_user(user),
        )

    @classmethod
    def authenticate(
        cls,
        session: Session,
        username: str,
        password: str,
        client_platform: ClientPlatform | None = None,
    ) -> LoginTokenPayload:
        """Xác thực tài khoản và cấp JWT Access Token phi trạng thái."""
        normalized_username = username.strip()
        user = UserRepository.get_by_username(session, normalized_username)
        if user is None or not verify_password(password, user.password_hash):
            raise UnauthorizedError("Tên đăng nhập hoặc mật khẩu không chính xác")

        cls._ensure_user_active(user)
        cls._ensure_platform_allowed(user.role, client_platform)

        access_token, expires_in = create_access_token(
            subject=user.user_id,
            role=user.role,
            username=user.username,
        )
        return LoginTokenPayload(
            access_token=access_token,
            token_type="bearer",
            expires_in=expires_in,
            user=cls.serialize_user(user),
        )

    @classmethod
    def get_active_user_from_token(cls, session: Session, token: str) -> User:
        """Giải mã Bearer JWT và truy xuất tài khoản đang hoạt động."""
        payload = decode_access_token(token)
        user = UserRepository.get_by_id(session, str(payload["sub"]))
        if user is None:
            raise UnauthorizedError("Tài khoản gắn với token không còn tồn tại")
        cls._ensure_user_active(user)
        return user
