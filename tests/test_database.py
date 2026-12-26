
import pytest
from sqlalchemy import text


@pytest.mark.asyncio
async def test_db_session_uses_test_database(db_session):
    result = await db_session.execute(
        text("SELECT current_database()")
    )

    database_name = result.scalar_one()

    assert database_name == "testdb"


@pytest.mark.asyncio
async def test_api_client_uses_test_database(api_client):
    response = await api_client.get("/db-test")

    assert response.status_code == 200
    assert response.json() == {
        "message": "Database Connected Successfully"
    }

    result = await api_client.get("/")

    assert result.status_code == 200
    assert result.json() == {
        "message": "Welcome to MedLink API"
    }


@pytest.mark.asyncio
async def test_database_transaction_rollback(db_session):
    await db_session.execute(
        text("""
            CREATE TEMPORARY TABLE test_rollback_check (
                id INTEGER PRIMARY KEY
            )
        """)
    )

    await db_session.execute(
        text("""
            INSERT INTO test_rollback_check (id)
            VALUES (999)
        """)
    )

    result = await db_session.execute(
        text("SELECT COUNT(*) FROM test_rollback_check")
    )

    assert result.scalar_one() == 1


@pytest.mark.asyncio
async def test_previous_test_temporary_table_is_gone(db_session):
    result = await db_session.execute(
        text("""
            SELECT to_regclass('pg_temp.test_rollback_check')
        """)
    )

    assert result.scalar_one() is None
