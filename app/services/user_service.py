import uuid
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from fastapi import HTTPException
from app.models import Accounts, User
from app.schemas import UserCreate
from app.services.auth_service import AuthService

class UserService:
    @staticmethod
    async def create_user(db: AsyncSession, payload: UserCreate) -> User:
        hashed_password = await AuthService.hash_password(payload.password)
        user = User(name=payload.name, email=payload.email, password=hashed_password)
        db.add(user)
        await db.commit()
        await db.refresh(user)
        return user

    @staticmethod
    async def get_user_by_id(db: AsyncSession, user_id: str) -> User:
        stmt = select(User).where(User.id == uuid.UUID(user_id))
        res = await db.execute(stmt)
        user = res.scalars().one_or_none()
        if not user:
            raise HTTPException(status_code=404, detail="User not found")
        return user

    @staticmethod
    async def get_user_by_email(db: AsyncSession, email: str) -> User | None:
        stmt = select(User).where(User.email == email)
        res = await db.execute(stmt)
        return res.scalars().one_or_none()

    @staticmethod
    async def get_user_accounts(db: AsyncSession, user_id: str) -> list[Accounts]:
        stmt = select(Accounts).where(Accounts.user_id == uuid.UUID(user_id))
        res = await db.execute(stmt)
        return res.scalars().all()

    @staticmethod
    async def get_user_dashboard(db: AsyncSession, user_id: str):
        user = await UserService.get_user_by_id(db, user_id)
        accounts = await UserService.get_user_accounts(db, user_id)
        return user, accounts

    @staticmethod
    async def delete_user(db: AsyncSession, user_id: str) -> User:
        user = await UserService.get_user_by_id(db, user_id)
        accounts = await UserService.get_user_accounts(db, user_id)
        if accounts:
            raise HTTPException(status_code=400, detail="User has accounts; delete accounts first")
        await db.delete(user)
        await db.commit()
        return user

    @staticmethod
    async def authenticate_user(db: AsyncSession, email: str, password: str) -> User | None:
        user = await AuthService.get_user_by_email(db, email)
        if not user:
            return None
        if not await AuthService.verify_password(password, user.password):
            return None
        return user
