import uuid
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from fastapi import HTTPException
from app.models import Accounts, AccountStatus
from app.schemas import AccountCreate

class AccountService:
    @staticmethod
    async def create_account(db: AsyncSession, payload: AccountCreate) -> Accounts:
        account = Accounts(user_id=payload.user_id, currency=payload.currency, balance=0)
        db.add(account)
        await db.commit()
        await db.refresh(account)
        return account

    @staticmethod
    async def get_account_by_id(db: AsyncSession, account_id: uuid.UUID) -> Accounts:
        stmt = select(Accounts).where(Accounts.id == account_id)
        res = await db.execute(stmt)
        account = res.scalars().one_or_none()
        if not account:
            raise HTTPException(status_code=404, detail="Account not found")
        return account

    @staticmethod
    async def get_accounts_for_user(db: AsyncSession, user_id: uuid.UUID) -> list[Accounts]:
        stmt = select(Accounts).where(Accounts.user_id == user_id)
        res = await db.execute(stmt)
        return res.scalars().all()

    @staticmethod
    async def update_account_status(db: AsyncSession, account_id: uuid.UUID, status: str) -> Accounts:
        account = await AccountService.get_account_by_id(db, account_id)
        if status == AccountStatus.CLOSED and account.balance != 0:
            raise HTTPException(status_code=400, detail="Account balance must be zero to close account")
        account.status = status
        await db.commit()
        await db.refresh(account)
        return account

    @staticmethod
    async def delete_account(db: AsyncSession, account_id: uuid.UUID) -> Accounts:
        account = await AccountService.get_account_by_id(db, account_id)
        if account.balance != 0 or account.pending_hold_amount != 0:
            raise HTTPException(status_code=400, detail="Account must have zero balance and no pending holds to delete")
        await db.delete(account)
        await db.commit()
        return account
