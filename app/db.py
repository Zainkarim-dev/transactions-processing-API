from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession, AsyncEngine, async_sessionmaker
from sqlalchemy.orm import declarative_base
from app.config import settings

db_url = settings.database_url
Base = declarative_base()
engine: AsyncEngine = create_async_engine(db_url, echo=True,pool_size=10, max_overflow=20, pool_timeout=30, pool_recycle=1800)
sessionlocal = async_sessionmaker(bind=engine,
                                   expire_on_commit=False, 
                                   class_=AsyncSession)


async def init_db():
    async with engine.begin()as cons :
        await cons.run_sync(Base.metadata.create_all)
