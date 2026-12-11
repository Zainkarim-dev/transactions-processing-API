import uuid
from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from app.models import Accounts, User
from app.schemas import UserCreate
from app.services.auth_service import AuthService


class AccountService:
    @staticmethod
    async def create_account(db: AsyncSession, user_id: uuid.UUID, currency: str):
        account = Accounts(user_id=user_id, currency=currency.upper())
        db.add(account)
        await db.commit()
        await db.refresh(account)
        return account

    @staticmethod
    async def get_account_by_id(db: AsyncSession, account_id: uuid.UUID) -> Accounts:
        stmt = select(Accounts).where(Accounts.id == account_id)
        res = await db.execute(stmt)
        account = res.scalars_one_or_none()
        if not account:
            raise HTTPException(status_code=404, detail="account not found")
        return account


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
    async def get_user_dashboard(db: AsyncSession, user_id: str) -> User:
        stmt = select(User).where(User.id == uuid.UUID(user_id))
        res = await db.execute(stmt)
        user = res.scalars_one_or_none()
        if not user:
            raise HTTPException(status_code=404, detail="user not found")
        return user
