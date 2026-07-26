from fastapi import Depends, HTTPException
from typing import AsyncGenerator
from sqlalchemy.ext.asyncio import AsyncSession
from app.db import sessionlocal



async def get_db() -> AsyncGenerator[AsyncSession, None]:
    async with sessionlocal() as session:
        try:
            yield session
        except Exception:
            await session.rollback()
            raise
            