import sys
import os
import asyncio # Thêm import asyncio
from sqlalchemy.ext.asyncio import create_async_engine
# Thêm thư mục gốc của dự án (nơi chứa thư mục 'app') vào sys.path
# Điều này cho phép Alembic tìm thấy các module trong 'app'
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from logging.config import fileConfig

from sqlalchemy import engine_from_config # Not strictly needed for async, but often present
from sqlalchemy import pool
# Không cần import AsyncEngine một cách tường minh ở đây nếu dùng create_async_engine

from alembic import context

# Import các models để Alembic nhận diện
from app.database.database import Base
# Import tất cả các models
from app.models import User, MediaAsset, SocialAccount, Post, PostMedia, PlatformPost, YouTubeMetadata
from app.configs.settings import settings

# this is the Alembic Config object, which provides
# access to the values within the .ini file in use.
config = context.config

# Interpret the config file for Python logging.
# This line sets up loggers basically.
if config.config_file_name is not None:
    fileConfig(config.config_file_name)

# add your model's MetaData object here
# for 'autogenerate' support
target_metadata = Base.metadata

# other values from the config, defined by the needs of env.py,
# can be acquired:
# my_important_option = config.get_main_option("my_important_option")
# ... etc.


def run_migrations_offline() -> None:
    """Run migrations in 'offline' mode.

    This configures the context with just a URL
    and not an Engine, though an Engine is acceptable
    here as well.  By skipping the Engine creation
    we don't even need a DBAPI to be available.

    Calls to context.execute() here emit the given string to the
    script output.

    """
    # Sử dụng DATABASE_URL từ settings cho offline mode.
    url = settings.DATABASE_URL
    context.configure(
        url=url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        # compare_type=True, # Có thể thêm nếu cần cho offline generation
    )

    with context.begin_transaction():
        context.run_migrations()

# Hàm này chứa logic đồng bộ mà Alembic cần để chạy migrations
def do_run_migrations(connection):
    context.configure(
        connection=connection,
        target_metadata=target_metadata,
        compare_type=True, # Giúp autogenerate phát hiện thay đổi kiểu dữ liệu tốt hơn
        # include_object=include_object, # Tùy chọn: để lọc những gì được autogenerate
        # process_revision_directives=process_revision_directives, # Tùy chọn: xử lý tùy chỉnh revision
    )

    with context.begin_transaction():
        context.run_migrations()


async def run_migrations_online_async() -> None:
    """Run migrations in 'online' mode using an async engine."""
    
    # Tạo AsyncEngine trực tiếp từ settings.DATABASE_URL
    connectable = create_async_engine(
        settings.DATABASE_URL,
        poolclass=pool.NullPool, # NullPool được khuyến nghị cho Alembic
        future=True, # Cho SQLAlchemy 2.0 style
    )

    # Kết nối bất đồng bộ và chạy migrations
    async with connectable.connect() as connection:
        # Chạy logic migration đồng bộ bên trong connection.run_sync
        await connection.run_sync(do_run_migrations)

    # Giải phóng engine
    await connectable.dispose()


if context.is_offline_mode():
    run_migrations_offline()
else:
    # Chạy hàm migration online bất đồng bộ
    asyncio.run(run_migrations_online_async())
