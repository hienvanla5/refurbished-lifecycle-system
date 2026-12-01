from logging.config import fileConfig

from sqlalchemy import create_engine, pool

import app.models  # noqa: F401 - Đăng ký toàn bộ 14 ORM models vào Base.metadata
from alembic import context
from app.core.config import settings
from app.db.base import Base

config = context.config

if config.config_file_name is not None:
    fileConfig(config.config_file_name, disable_existing_loggers=False)

target_metadata = Base.metadata


def get_database_url() -> str:
    """Ưu tiên sqlalchemy.url truyền tường minh (cho test), mặc định dùng settings.DATABASE_URL."""
    configured_url = config.get_main_option("sqlalchemy.url")
    if configured_url:
        return configured_url
    return settings.DATABASE_URL


def run_migrations_offline() -> None:
    """Chạy migration ở chế độ offline (xuất SQL không cần kết nối DB trực tiếp)."""
    context.configure(
        url=get_database_url(),
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        compare_type=True,
    )

    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    """Chạy migration ở chế độ online với kết nối PostgreSQL thực tế."""
    connectable = create_engine(
        get_database_url(),
        poolclass=pool.NullPool,
        future=True,
    )

    with connectable.connect() as connection:
        context.configure(
            connection=connection,
            target_metadata=target_metadata,
            compare_type=True,
        )

        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
