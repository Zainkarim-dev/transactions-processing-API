from sqlalchemy import text
from sqlalchemy.ext.asyncio import (
    AsyncConnection,
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.orm import declarative_base
from app.config import settings

db_url = settings.database_url
Base = declarative_base()
engine: AsyncEngine = create_async_engine(
    db_url,
    echo=False,
    pool_size=10,
    max_overflow=20,
    pool_timeout=30,
    pool_recycle=1800,
)
sessionlocal = async_sessionmaker(bind=engine,
                                   expire_on_commit=False, 
                                   class_=AsyncSession)


async def initialize_schema(connection: AsyncConnection) -> None:
    await connection.run_sync(Base.metadata.create_all)
    await connection.execute(
        text("ALTER TABLE holds ADD COLUMN IF NOT EXISTS idempotency_key VARCHAR(36)")
    )
    await connection.execute(
        text(
            "CREATE UNIQUE INDEX IF NOT EXISTS uq_holds_idempotency_key "
            "ON holds (idempotency_key)"
        )
    )
    await connection.execute(
        text(
            "CREATE INDEX IF NOT EXISTS ix_transactions_account_id_created_at "
            "ON transactions (account_id, created_at)"
        )
    )


async def init_db():
    async with engine.begin() as connection:
        await initialize_schema(connection)
