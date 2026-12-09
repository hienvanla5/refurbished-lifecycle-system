from typing import Any

from app.models import Customer, CustomerType
from app.schemas.device import MaskedSellerPayload

_MASKED_KEYS = frozenset(
    {
        "phone",
        "phone_number",
        "buyer_phone",
        "seller_phone",
        "customer_phone",
        "cccd",
        "cccd_number",
        "buyer_cccd",
        "seller_cccd",
        "customer_cccd",
    }
)
_REDACTED_KEYS = frozenset(
    {
        "address",
        "buyer_address",
        "seller_address",
        "customer_address",
        "password",
        "new_password",
        "password_hash",
        "access_token",
        "refresh_token",
        "api_key",
        "secret",
    }
)


def mask_sensitive_tail(value: str | None, keep_last: int = 4) -> str | None:
    """Che ký tự nhạy cảm đầu chuỗi và giữ lại `keep_last` ký tự cuối (BR-06, NFR-03)."""
    if value is None:
        return None
    if len(value) <= keep_last:
        return "*" * len(value)
    return ("*" * (len(value) - keep_last)) + value[-keep_last:]


def build_masked_customer(customer: Customer) -> MaskedSellerPayload:
    """Chuyển đổi ORM Customer sang DTO đã che SĐT/CCCD và ẩn hoàn toàn địa chỉ."""
    return MaskedSellerPayload(
        customer_id=customer.customer_id,
        full_name=customer.full_name,
        customer_type=CustomerType(customer.customer_type),
        masked_phone_number=mask_sensitive_tail(customer.phone_number) or "****",
        masked_cccd_number=mask_sensitive_tail(customer.cccd_number),
    )


def _sanitize_nested_value(value: Any) -> Any:
    if isinstance(value, dict):
        return sanitize_audit_metadata(value)
    if isinstance(value, list):
        return [_sanitize_nested_value(item) for item in value]
    return value


def sanitize_audit_metadata(payload_json: dict[str, Any] | None) -> dict[str, Any] | None:
    """Lọc/che mọi trường PII hoặc secret nếu vô tình xuất hiện trong audit_logs.payload_json."""
    if payload_json is None:
        return None

    sanitized: dict[str, Any] = {}
    for key, value in payload_json.items():
        lowered = key.lower()
        if lowered in _REDACTED_KEYS:
            continue
        if lowered in _MASKED_KEYS:
            sanitized[key] = mask_sensitive_tail(str(value)) if value is not None else None
            continue
        sanitized[key] = _sanitize_nested_value(value)
    return sanitized
