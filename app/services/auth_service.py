from passlib.context import CryptContext
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from app.models import User
pwd_context = CryptContext(schemes=["argon2"], deprecated="auto")

class AuthService:
    @staticmethod
    async def verify_password(plain_password: str, hashed_password: str) -> bool:
        return pwd_context.verify(plain_password, hashed_password)

    @staticmethod
    async def get_user_by_email(db: AsyncSession, email: str):
        stmt = select(User).where(User.email == email)
        res = await db.execute(stmt)
        return res.scalars().one_or_none()

    @staticmethod
    async def hash_password(password: str) -> str:
        return pwd_context.hash(password)
