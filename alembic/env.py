from logging.config import fileConfig
import sys
import os
import importlib
import pkgutil
from dotenv import load_dotenv

from sqlalchemy import engine_from_config
from sqlalchemy import pool

from alembic import context

# Add the project root to the Python path
project_root = os.path.dirname(os.path.dirname(__file__))
sys.path.insert(0, project_root)

# Load environment variables from .env (if present) and set fallbacks required by settings
load_dotenv(os.path.join(project_root, '.env'))
# Also try to load from repository root (one level above project_root) if exists
repo_root = os.path.dirname(project_root)
load_dotenv(os.path.join(repo_root, '.env'))

os.environ.setdefault('SECRET_KEY', 'dummy_key_for_migration')
os.environ.setdefault('ENCRYPTION_KEY', 'dummy_key_for_migration')
os.environ.setdefault('DATABASE_URL', 'postgresql+asyncpg://postgres:root@localhost:5432/dangbaitudong')
os.environ.setdefault('FACEBOOK_APP_ID', 'dummy')
os.environ.setdefault('FACEBOOK_APP_SECRET', 'dummy')
os.environ.setdefault('MAIL_USERNAME', 'dummy')
os.environ.setdefault('MAIL_PASSWORD', 'dummy')
os.environ.setdefault('MAIL_FROM', 'dummy@example.com')
os.environ.setdefault('MAIL_PORT', '587')
os.environ.setdefault('MAIL_SERVER', 'smtp.example.com')
os.environ.setdefault('MAIL_FROM_NAME', 'dummy')
os.environ.setdefault('YOUTUBE_CLIENT_ID', 'dummy')
os.environ.setdefault('YOUTUBE_CLIENT_SECRET', 'dummy')
os.environ.setdefault('CLIENT_ORIGIN', 'http://localhost:5173')

# Load app settings and Base
from app.configs.settings import settings
from app.database.database import Base

# Dynamically import all models from app.models to register them with Base.metadata
try:
    import app.models as models_pkg
    for _, module_name, _ in pkgutil.iter_modules(models_pkg.__path__):
        importlib.import_module(f"app.models.{module_name}")
except Exception as e:
    # Fallback: explicitly import some known models if dynamic import fails
    try:
        from app.models import user, service, brand, product_component  # noqa: F401
    except Exception:
        pass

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
    # Ensure sqlalchemy.url is set from settings if not provided in alembic.ini
    url = config.get_main_option("sqlalchemy.url")
    if not url:
        # Derive a sync URL for Alembic from app async URL
        app_url = settings.DATABASE_URL
        sync_url = app_url.replace('+asyncpg', '+psycopg2') if '+asyncpg' in app_url else app_url
        config.set_main_option("sqlalchemy.url", sync_url)
        url = sync_url
    context.configure(
        url=url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
    )

    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    """Run migrations in 'online' mode.

    In this scenario we need to create an Engine
    and associate a connection with the context.

    """
    # Ensure sqlalchemy.url is set from settings if not provided in alembic.ini
    if not config.get_main_option("sqlalchemy.url"):
        app_url = settings.DATABASE_URL
        sync_url = app_url.replace('+asyncpg', '+psycopg2') if '+asyncpg' in app_url else app_url
        config.set_main_option("sqlalchemy.url", sync_url)

    connectable = engine_from_config(
        config.get_section(config.config_ini_section, {}),
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )

    with connectable.connect() as connection:
        context.configure(
            connection=connection, target_metadata=target_metadata
        )

        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
