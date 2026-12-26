
import asyncio
import os
from logging.config import fileConfig
from pathlib import Path

from dotenv import load_dotenv
from sqlalchemy import pool
from sqlalchemy.engine import Connection, make_url
from sqlalchemy.ext.asyncio import async_engine_from_config

from alembic import context


# Project root
PROJECT_ROOT = Path(__file__).resolve().parents[1]

# Select environment before importing DBSettings.
if os.getenv("ENV_MODE") == "test":
    test_env_file = PROJECT_ROOT / ".env.test"
    load_dotenv(test_env_file, override=True)

    test_database_url = os.getenv("TEST_DATABASE_URL")

    if not test_database_url:
        raise RuntimeError(
            "TEST_DATABASE_URL is missing from .env.test"
        )

    test_url = make_url(test_database_url)

    # Strict safety check: only allow the dedicated test database.
    if (
        test_url.database != "testdb"
        or test_url.username != "testuser"
        or test_url.host != "localhost"
        or test_url.port != 5432
    ):
        raise RuntimeError(
            "Refusing migration: unexpected test database target"
        )

else:
    load_dotenv(PROJECT_ROOT / ".env", override=False)


# Import database settings only after environment loading.
from app.core.database import DBSettings
from app.models import Base


# Alembic configuration
config = context.config

if config.config_file_name is not None:
    fileConfig(config.config_file_name)

target_metadata = Base.metadata

# Escape percent signs for Alembic config interpolation.
database_url = DBSettings().db_url
config.set_main_option(
    "sqlalchemy.url",
    database_url.replace("%", "%%"),
)


def run_migrations_offline() -> None:
    url = config.get_main_option("sqlalchemy.url")

    context.configure(
        url=url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
    )

    with context.begin_transaction():
        context.run_migrations()


def do_run_migrations(connection: Connection) -> None:
    context.configure(
        connection=connection,
        target_metadata=target_metadata,
    )

    with context.begin_transaction():
        context.run_migrations()


async def run_async_migrations() -> None:
    connectable = async_engine_from_config(
        config.get_section(config.config_ini_section, {}),
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )

    try:
        async with connectable.connect() as connection:
            await connection.run_sync(do_run_migrations)
    finally:
        await connectable.dispose()


def run_migrations_online() -> None:
    asyncio.run(run_async_migrations())


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
