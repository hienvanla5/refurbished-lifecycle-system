from datetime import datetime
from enum import StrEnum
from typing import Annotated
from uuid import uuid4

from sqlalchemy import CheckConstraint, DateTime, String, func
from sqlalchemy.orm import mapped_column


def generate_uuid_str() -> str:
    """Sinh khóa chính UUID v4 dạng chuỗi 36 ký tự."""
    return str(uuid4())


def enum_check(column_name: str, enum_cls: type[StrEnum], table_name: str) -> CheckConstraint:
    """Tạo CHECK constraint khớp chính xác các giá trị của StrEnum và SQL DDL."""
    allowed = ", ".join(f"'{member.value}'" for member in enum_cls)
    return CheckConstraint(
        f"{column_name} IN ({allowed})",
        name=f"ck_{table_name}_{column_name}",
    )


StrPK36 = Annotated[
    str,
    mapped_column(String(36), primary_key=True, default=generate_uuid_str),
]

CreatedAtCol = Annotated[
    datetime,
    mapped_column(DateTime, nullable=False, server_default=func.current_timestamp()),
]

UpdatedAtCol = Annotated[
    datetime,
    mapped_column(
        DateTime,
        nullable=False,
        server_default=func.current_timestamp(),
        onupdate=func.current_timestamp(),
    ),
]
