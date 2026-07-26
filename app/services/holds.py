import uuid
from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from app.models import Accounts as Account, HoldingStatus, Transactions, LedgerEntry, transactionType, TransactionStatus, Hold
from app.schemas import HoldRequest

class Hold_service:
    @staticmethod
    async def create_hold(db: AsyncSession, payload: HoldRequest, idempotency_key: str) -> Hold:
        async with db.begin():
            stmt = select(Hold).where(Hold.idempotency_key == idempotency_key).with_for_update()
            res = await db.execute(stmt)
            existing_hold = res.scalars_one_or_none()
            if existing_hold:
                return existing_hold

            stmt = select(Account).where(Account.id == payload.account_id).with_for_update()
            res = await db.execute(stmt)
            account = res.scalars_one_or_none()
            if not account:
                raise HTTPException(status_code=404, detail="account not found")

            available_balance = account.balance - account.pending_hold_amount
            if available_balance < payload.amount:
                raise HTTPException(status_code=400, detail="insufficient funds to create hold")

            new_hold = Hold(
                idempotency_key=idempotency_key,
                account_id=payload.account_id,
                amount=payload.amount,
                currency=payload.currency,
                reference_reason=payload.reference_reason,
                status=HoldingStatus.PENDING,
            )
            db.add(new_hold)
            account.pending_hold_amount += payload.amount
            await db.flush()
            await db.refresh(new_hold)
            return new_hold

    @staticmethod
    async def capture_hold(db: AsyncSession, hold_id: uuid.UUID) -> Transactions:
        async with db.begin():
            stmt = select(Hold).where(Hold.id == hold_id).with_for_update()
            res = await db.execute(stmt)
            hold = res.scalars_one_or_none()
            if not hold or hold.status != HoldingStatus.PENDING:
                raise HTTPException(status_code=404, detail="hold not found")

            stmt = select(Account).where(Account.id == hold.account_id).with_for_update()
            res = await db.execute(stmt)
            account = res.scalars_one_or_none()
            if not account:
                raise HTTPException(status_code=404, detail="account not found")

            tx = Transactions(
                account_id=hold.account_id,
                amount=hold.amount,
                type=transactionType.DEBIT,
                status=TransactionStatus.COMPLETED,
                currency=account.currency,
                reference_reason=f"Capture hold {hold.id}",
                reference=str(uuid.uuid4()),
                idempotency_key=str(uuid.uuid4()),
            )
            db.add(tx)
            await db.flush()
            debit = LedgerEntry(transaction_id=tx.id, account_id=account.id, amount=hold.amount, type=transactionType.DEBIT)
            db.add(debit)
            account.balance -= hold.amount
            account.pending_hold_amount -= hold.amount
            hold.status = HoldingStatus.COMPLETED
            await db.refresh(tx)
            return tx

    @staticmethod
    async def release_hold(db: AsyncSession, hold_id: uuid.UUID) -> Hold:
        async with db.begin():
            stmt = select(Hold).where(Hold.id == hold_id).with_for_update()
            res = await db.execute(stmt)
            hold = res.scalars_one_or_none()
            if not hold or hold.status != HoldingStatus.PENDING:
                raise HTTPException(status_code=404, detail="hold not found")

            stmt = select(Account).where(Account.id == hold.account_id).with_for_update()
            res = await db.execute(stmt)
            account = res.scalars_one_or_none()
            if not account:
                raise HTTPException(status_code=404, detail="account not found")

            account.pending_hold_amount -= hold.amount
            hold.status = HoldingStatus.COMPLETED
            await db.refresh(hold)
            return hold

    @staticmethod
    async def get_hold_by_id(db: AsyncSession, hold_id: uuid.UUID) -> Hold:
        stmt = select(Hold).where(Hold.id == hold_id)
        res = await db.execute(stmt)
        hold = res.scalars_one_or_none()
        if not hold:
            raise HTTPException(status_code=404, detail="hold not found")
        return hold

    @staticmethod
    async def get_holds_for_account(db: AsyncSession, account_id: uuid.UUID) -> list[Hold]:
        stmt = select(Hold).where(Hold.account_id == account_id).order_by(Hold.created_at.desc())
        res = await db.execute(stmt)
        return res.scalars().all()
             