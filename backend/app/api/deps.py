from collections.abc import Callable
from typing import Annotated

from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.exceptions import ForbiddenError, UnauthorizedError
from app.db.session import get_db
from app.models import User, UserRole
from app.services import AuthService

bearer_scheme = HTTPBearer(
    auto_error=False,
    scheme_name="BearerAuth",
    description="Nhập JWT Access Token nhận từ POST /api/v1/auth/login",
)


def get_current_user(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer_scheme)],
    db: Annotated[Session, Depends(get_db)],
) -> User:
    """FastAPI dependency giải mã JWT Bearer và trả về tài khoản User đang hoạt động."""
    if credentials is None or credentials.scheme.lower() != "bearer" or not credentials.credentials:
        raise UnauthorizedError("Thiếu hoặc sai định dạng Authorization Bearer token")
    return AuthService.get_active_user_from_token(db, credentials.credentials)


CurrentUser = Annotated[User, Depends(get_current_user)]


def require_roles(*allowed_roles: UserRole | str) -> Callable[..., User]:
    """Dependency factory kiểm tra phân quyền RBAC theo tập vai trò được phép (TR-10)."""
    normalized_roles = frozenset(
        role.value if isinstance(role, UserRole) else str(role)
        for role in allowed_roles
    )
    if not normalized_roles:
        raise ValueError("require_roles phải khai báo ít nhất 1 vai trò hợp lệ")

    def _role_guard(current_user: CurrentUser) -> User:
        if current_user.role not in normalized_roles:
            raise ForbiddenError("Vai trò hiện tại không có quyền thực hiện thao tác này")
        return current_user

    return _role_guard
