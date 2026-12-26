
import os
from pathlib import Path
from collections.abc import AsyncIterator

import pytest_asyncio
from dotenv import load_dotenv
from httpx import ASGITransport, AsyncClient
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import AsyncSession


# --------------------------------------------------
# 1. TEST DATABASE CONFIGURATION
# --------------------------------------------------

PROJECT_ROOT = Path(__file__).resolve().parents[1]
TEST_ENV_FILE = PROJECT_ROOT / ".env.test"

# Force test mode before importing application modules.
os.environ["ENV_MODE"] = "test"

# Load test database settings.
load_dotenv(TEST_ENV_FILE, override=True)

test_database_url = os.getenv("TEST_DATABASE_URL")

if not test_database_url:
    raise RuntimeError(
        "TEST_DATABASE_URL is missing from .env.test"
    )

# Safety check: refuse to run tests against another database.
test_url = make_url(test_database_url)

if (
    test_url.database != "testdb"
    or test_url.username != "testuser"
):
    raise RuntimeError(
        "Refusing to run tests: unexpected test database target"
    )


# --------------------------------------------------
# 2. APPLICATION IMPORTS
# --------------------------------------------------

from app.core.auth import get_current_user
from app.core.database import DBSessionManager, get_db
from app.main import app


# --------------------------------------------------
# 3. DATABASE SESSION FIXTURE
# --------------------------------------------------

@pytest_asyncio.fixture
async def db_session() -> AsyncIterator[AsyncSession]:

    engine = DBSessionManager.engine

    if engine is None:
        raise RuntimeError(
            "Test database engine is not initialized"
        )

    try:
        async with engine.connect() as connection:

            transaction = await connection.begin()

            session = AsyncSession(
                bind=connection,
                expire_on_commit=False,
                join_transaction_mode="create_savepoint",
            )

            try:
                yield session

            finally:
                await session.close()

                if transaction.is_active:
                    await transaction.rollback()

    finally:
        # Dispose pooled connections to avoid
        # reusing connections across event loops.
        await engine.dispose()



# --------------------------------------------------
# 4. API CLIENT FIXTURE
# --------------------------------------------------

@pytest_asyncio.fixture
async def api_client(
    db_session: AsyncSession,
) -> AsyncIterator[AsyncClient]:

    previous_get_db = app.dependency_overrides.get(get_db)

    # Reuse the test connection, but create a separate
    # AsyncSession for each API request.
    connection = db_session.bind

    async def override_get_db():
        async with AsyncSession(
            bind=connection,
            expire_on_commit=False,
            join_transaction_mode="create_savepoint",
        ) as api_session:
            yield api_session

    app.dependency_overrides[get_db] = override_get_db

    try:
        transport = ASGITransport(app=app)

        async with AsyncClient(
            transport=transport,
            base_url="http://testserver",
        ) as client:
            yield client

    finally:
        if previous_get_db is None:
            app.dependency_overrides.pop(get_db, None)
        else:
            app.dependency_overrides[get_db] = previous_get_db
