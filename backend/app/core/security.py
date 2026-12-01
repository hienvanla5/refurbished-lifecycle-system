import bcrypt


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
