
import os
import contextlib
from collections.abc import AsyncIterator
from typing import Annotated, Any

from fastapi import Depends
from loguru import logger
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy.ext.asyncio import (
    AsyncConnection,
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.orm import declarative_base


# Define the base for declarative models
Base = declarative_base()


class DBSettings(BaseSettings):
    db_name: str = ""
    db_user: str = ""
    db_password: str = ""
    db_host: str = "localhost"
    db_port: int = 5432
    test_database_url: str | None = None

    model_config = SettingsConfigDict(
        env_file=".env",
        extra="ignore",
    )

    @property
    def db_url(self) -> str:
        # Use a separate database only in test mode
        if os.getenv("ENV_MODE") == "test":
            if not self.test_database_url:
                raise ValueError(
                    "TEST_DATABASE_URL is required in test mode"
                )
            return self.test_database_url

        # Normal development/production database
        return (
            f"postgresql+asyncpg://{self.db_user}:"
            f"{self.db_password}@{self.db_host}:"
            f"{self.db_port}/{self.db_name}"
        )


_DBSettings = DBSettings()


def get_engine(host: str, **engine_kwargs: Any) -> AsyncEngine:
    return create_async_engine(host, **engine_kwargs)


engine = get_engine(
    _DBSettings.db_url,
    echo=False,
    pool_size=10,
    max_overflow=20,
    pool_timeout=30,
)


class DatabaseSessionManager:
    def __init__(self) -> None:
        self.engine: AsyncEngine | None = engine

        self._sessionmaker: async_sessionmaker[AsyncSession] | None = (
            async_sessionmaker(
                autocommit=False,
                class_=AsyncSession,
                autoflush=False,
                bind=self.engine,
            )
        )

    async def close(self) -> None:
        if self.engine is None:
            msg = "DatabaseSessionManager is not initialized"
            raise Exception(msg)

        await self.engine.dispose()
        self.engine = None
        self._sessionmaker = None
        logger.info("Database Connections closed")

    @contextlib.asynccontextmanager
    async def connect(self) -> AsyncIterator[AsyncConnection]:
        if self.engine is None:
            msg = "DatabaseSessionManager is not initialized"
            raise Exception(msg)

        async with self.engine.begin() as connection:
            try:
                logger.info("Database[R] Connection established")
                yield connection
            except Exception:
                await connection.rollback()
                raise
            finally:
                await connection.close()
                logger.info("Database[R] Connections closed")

    @contextlib.asynccontextmanager
    async def session(self) -> AsyncIterator[AsyncSession]:
        if self._sessionmaker is None:
            msg = "DatabaseSessionManager is not initialized"
            raise Exception(msg)

        session = self._sessionmaker()

        try:
            logger.info("Database Connection established!")
            yield session
        except Exception:
            await session.rollback()
            raise
        finally:
            await session.close()
            logger.info("Database Connections closed")


DBSessionManager = DatabaseSessionManager()


async def get_db() -> AsyncIterator[AsyncSession]:
    async with DBSessionManager.session() as session:
        yield session


async def get_db_connect() -> AsyncIterator[AsyncConnection]:
    async with DBSessionManager.connect() as connect:
        yield connect


SQLALCHEMY_DATABASE_URL = _DBSettings.db_url

DBSessionDep = Annotated[AsyncSession, Depends(get_db)]
