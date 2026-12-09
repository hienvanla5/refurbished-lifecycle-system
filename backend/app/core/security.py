from datetime import UTC, datetime, timedelta
from typing import Any

import bcrypt
from jose import JWTError, jwt

from app.core.config import settings
from app.core.exceptions import UnauthorizedError


def hash_password(plain_password: str) -> str:
    """Băm mật khẩu bằng bcrypt (NFR-02)."""
    if not plain_password:
        raise ValueError("Mật khẩu không được để trống")
    encoded = plain_password.encode("utf-8")
    if len(encoded) > 72:
        raise ValueError("Mật khẩu vượt quá giới hạn 72 byte của bcrypt")
    return bcrypt.hashpw(encoded, bcrypt.gensalt()).decode("utf-8")


def verify_password(plain_password: str, password_hash: str) -> bool:
    """Xác thực mật khẩu thuần với chuỗi băm bcrypt đã lưu."""
    if not plain_password or not password_hash:
        return False
    encoded = plain_password.encode("utf-8")
    if len(encoded) > 72:
        return False
    try:
        return bcrypt.checkpw(encoded, password_hash.encode("utf-8"))
    except ValueError:
        return False


def create_access_token(
    subject: str,
    role: str,
    username: str,
    expires_minutes: int | None = None,
) -> tuple[str, int]:
    """Tạo JWT Access Token kèm `sub`, `role`, `username`, `iat`, `exp` và thời hạn (giây)."""
    minutes = (
        settings.ACCESS_TOKEN_EXPIRE_MINUTES
        if expires_minutes is None
        else expires_minutes
    )
    now = datetime.now(UTC)
    expire_at = now + timedelta(minutes=minutes)
    payload: dict[str, Any] = {
        "sub": subject,
        "role": role,
        "username": username,
        "iat": int(now.timestamp()),
        "exp": int(expire_at.timestamp()),
    }
    token = jwt.encode(payload, settings.JWT_SECRET_KEY, algorithm=settings.JWT_ALGORITHM)
    return token, minutes * 60


def decode_access_token(token: str) -> dict[str, Any]:
    """Giải mã và xác thực chữ ký/hạn dùng JWT Access Token."""
    try:
        payload = jwt.decode(
            token,
            settings.JWT_SECRET_KEY,
            algorithms=[settings.JWT_ALGORITHM],
        )
    except JWTError as exc:
        raise UnauthorizedError("Token xác thực không hợp lệ hoặc đã hết hạn") from exc

    if not payload.get("sub") or not payload.get("role"):
        raise UnauthorizedError("Token thiếu thông tin định danh hoặc vai trò")
    return payload


def is_root_admin_username(username: str) -> bool:
    """Kiểm tra username có khớp tài khoản Quản trị gốc cấu hình trong ROOT_ADMIN_USERNAME."""
    root_username = settings.ROOT_ADMIN_USERNAME.strip().lower()
    return bool(root_username) and username.strip().lower() == root_username


def is_root_admin_user(user: Any) -> bool:
    """Xác định tài khoản Quản trị gốc (Protected Root Owner — Biến thể 1B)."""
    role_value = getattr(user, "role", None)
    username = getattr(user, "username", "")
    return role_value == "ADMIN" and is_root_admin_username(str(username or ""))
