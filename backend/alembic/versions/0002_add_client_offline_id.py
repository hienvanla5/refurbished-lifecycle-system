"""add client_offline_id to inspection_records for idempotent offline sync (TR-03).

Revision ID: 0002
Revises: 0001
Create Date: 2026-12-04 13:45:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "0002"
down_revision: str | Sequence[str] | None = "0001"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Bổ sung cột client_offline_id & ràng buộc UNIQUE chống đồng bộ trùng (TR-03)."""
    op.add_column(
        "inspection_records",
        sa.Column("client_offline_id", sa.String(length=64), nullable=True),
    )
    op.create_unique_constraint(
        "uq_inspection_records_client_offline_id",
        "inspection_records",
        ["client_offline_id"],
    )


def downgrade() -> None:
    """Gỡ bỏ cột và ràng buộc client_offline_id khi rollback migration 0002."""
    op.drop_constraint(
        "uq_inspection_records_client_offline_id",
        "inspection_records",
        type_="unique",
    )
    op.drop_column("inspection_records", "client_offline_id")
