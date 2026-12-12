import uuid
from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from app.models import (
    AccountStatus,
    Accounts as Account,
    Hold,
    HoldingStatus,
    LedgerEntry,
    TransactionStatus,
    Transactions,
    transactionType,
)
from app.schemas import HoldRequest


async def _get_hold_by_idempotency_key(
    db: AsyncSession, idempotency_key: str
) -> Hold | None:
    result = await db.execute(
        select(Hold).where(Hold.idempotency_key == idempotency_key)
    )
    return result.scalars().one_or_none()


class Hold_service:
    @staticmethod
    async def create_hold(db: AsyncSession, payload: HoldRequest, idempotency_key: str) -> Hold:
        try:
            async with db.begin():
                hold = await _get_hold_by_idempotency_key(db, idempotency_key)
                if hold is None:
                    result = await db.execute(
                        select(Account)
                        .where(Account.id == payload.account_id)
                        .with_for_update()
                    )
                    account = result.scalars().one_or_none()
                    if account is None:
                        raise HTTPException(status_code=404, detail="Account not found")

                    hold = await _get_hold_by_idempotency_key(db, idempotency_key)
                    if hold is None:
                        if account.status != AccountStatus.ACTIVE.value:
                            raise HTTPException(
                                status_code=400, detail="Account not active"
                            )
                        if account.currency != payload.currency:
                            raise HTTPException(
                                status_code=400, detail="Currency mismatch"
                            )
                        available_balance = (
                            account.balance - account.pending_hold_amount
                        )
                        if available_balance < payload.amount:
                            raise HTTPException(
                                status_code=400,
                                detail="Insufficient funds to create hold",
                            )

                        hold = Hold(
                            account_id=account.id,
                            amount=payload.amount,
                            idempotency_key=idempotency_key,
                            status=HoldingStatus.PENDING.value,
                        )
                        db.add(hold)
                        account.pending_hold_amount += payload.amount
                        await db.flush()
        except IntegrityError:
            await db.rollback()
            hold = await _get_hold_by_idempotency_key(db, idempotency_key)
            if hold is None:
                raise

        return hold

    @staticmethod
    async def capture_hold(db: AsyncSession, hold_id: uuid.UUID) -> Transactions:
        async with db.begin():
            stmt = select(Hold).where(Hold.id == hold_id).with_for_update()
            res = await db.execute(stmt)
            hold = res.scalars().one_or_none()
            if not hold or hold.status != HoldingStatus.PENDING.value:
                raise HTTPException(status_code=404, detail="hold not found")

            stmt = select(Account).where(Account.id == hold.account_id).with_for_update()
            res = await db.execute(stmt)
            account = res.scalars().one_or_none()
            if not account:
                raise HTTPException(status_code=404, detail="account not found")

            tx = Transactions(
                account_id=hold.account_id,
                amount=hold.amount,
                type=transactionType.DEBIT.value,
                status=TransactionStatus.COMPLETED.value,
                currency=account.currency,
                reference_reason=f"Capture hold {hold.id}",
                reference=str(uuid.uuid4()),
                idempotency_key=str(uuid.uuid4()),
            )
            db.add(tx)
            await db.flush()
            debit = LedgerEntry(transaction_id=tx.id, account_id=account.id, amount=hold.amount, type=transactionType.DEBIT.value)
            db.add(debit)
            account.balance -= hold.amount
            account.pending_hold_amount -= hold.amount
            hold.status = HoldingStatus.COMPLETED.value
            await db.refresh(tx)
            return tx

    @staticmethod
    async def release_hold(db: AsyncSession, hold_id: uuid.UUID) -> Hold:
        async with db.begin():
            stmt = select(Hold).where(Hold.id == hold_id).with_for_update()
            res = await db.execute(stmt)
            hold = res.scalars().one_or_none()
            if not hold or hold.status != HoldingStatus.PENDING.value:
                raise HTTPException(status_code=404, detail="hold not found")

            stmt = select(Account).where(Account.id == hold.account_id).with_for_update()
            res = await db.execute(stmt)
            account = res.scalars().one_or_none()
            if not account:
                raise HTTPException(status_code=404, detail="account not found")

            account.pending_hold_amount -= hold.amount
            hold.status = HoldingStatus.COMPLETED.value
            await db.refresh(hold)
            return hold

    @staticmethod
    async def get_hold_by_id(db: AsyncSession, hold_id: uuid.UUID) -> Hold:
        stmt = select(Hold).where(Hold.id == hold_id)
        res = await db.execute(stmt)
        hold = res.scalars().one_or_none()
        if not hold:
            raise HTTPException(status_code=404, detail="hold not found")
        return hold

    @staticmethod
    async def get_holds_for_account(db: AsyncSession, account_id: uuid.UUID) -> list[Hold]:
        stmt = select(Hold).where(Hold.account_id == account_id).order_by(Hold.created_at.desc())
        res = await db.execute(stmt)
        return res.scalars().all()
             