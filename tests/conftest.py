import os

import pytest
from sqlalchemy import text
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

configured_test_database_url = os.getenv("TEST_DATABASE_URL")
os.environ.setdefault(
    "DATABASE_URL",
    configured_test_database_url
    or "postgresql+asyncpg://postgres:postgres@localhost:5432/transactions_test",
)
os.environ.setdefault("SECRET_KEY", "test-secret-key-for-unit-tests-only-32-chars")

import app.models
from app.db import Base, initialize_schema


@pytest.fixture(scope="session")
def anyio_backend():
    return "asyncio"


@pytest.fixture(scope="session")
def test_database_url():
    url = os.getenv("TEST_DATABASE_URL")
    if not url:
        pytest.skip("Set TEST_DATABASE_URL to run PostgreSQL integration tests")
    database_name = make_url(url).database
    if not database_name or not database_name.endswith("_test"):
        pytest.fail("TEST_DATABASE_URL must target a dedicated database ending in _test")
    return url


@pytest.fixture(scope="session")
async def test_engine(test_database_url, anyio_backend):
    engine = create_async_engine(test_database_url, echo=False)
    async with engine.begin() as connection:
        await initialize_schema(connection)
    yield engine
    async with engine.begin() as connection:
        await connection.run_sync(Base.metadata.drop_all)
    await engine.dispose()


@pytest.fixture
async def db_session(test_engine, anyio_backend):
    async with test_engine.begin() as connection:
        await connection.execute(
            text(
                "TRUNCATE TABLE outbox_events, holds, ledgerentry, transactions, "
                "accounts, users RESTART IDENTITY CASCADE"
            )
        )
    session_factory = async_sessionmaker(
        test_engine,
        class_=AsyncSession,
        expire_on_commit=False,
    )
    async with session_factory() as session:
        yield session
