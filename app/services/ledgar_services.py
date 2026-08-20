import uuid
import json
from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from app.models import Accounts as Account, Transactions, LedgerEntry, OutboxEvent, AccountStatus, transactionType, TransactionStatus
from app.schemas import TransactionRequest, DebitRequest

class ledgar_services:
    @staticmethod
    async def process_deposit(db: AsyncSession, payload: DebitRequest, idempotency_key: str) -> Transactions:
        stmt = select(Transactions).where(Transactions.idempotency_key == idempotency_key)
        res = await db.execute(stmt)
        existing_tx = res.scalars_one_or_none()
        if existing_tx:
            return existing_tx

        async with db.begin():
            stmt = select(Account).where(Account.id == payload.account_id).with_for_update()
            res = await db.execute(stmt)
            account = res.scalars_one_or_none()
            if not account:
                raise HTTPException(status_code=404, detail="account not found")
            if account.currency != payload.currency:
                raise HTTPException(status_code=400, detail="currency mismatch")
            if account.status != AccountStatus.ACTIVE:
                raise HTTPException(status_code=400, detail="account not active")

            tx = Transactions(
                idempotency_key=idempotency_key,
                account_id=payload.account_id,
                amount=payload.amount,
                type=transactionType.CREDIT,
                status=TransactionStatus.COMPLETED,
                currency=payload.currency,
                reference=str(uuid.uuid4()),
                reference_reason=payload.reference_reason,
            )
            db.add(tx)
            await db.flush()
            entry = LedgerEntry(transaction_id=tx.id, account_id=account.id, amount=payload.amount, type=transactionType.CREDIT)
            db.add(entry)
            account.balance += payload.amount
            event = OutboxEvent(
                event_type="TRANSACTIONS_DEPOSIT_COMPLETE",
                payload=json.dumps({
                    "transaction_id": str(tx.id),
                    "account_id": str(account.id),
                    "amount": str(payload.amount),
                }),
            )
            db.add(event)
            await db.refresh(tx)
            return tx

    @staticmethod
    async def process_transfer(db: AsyncSession, payload: TransactionRequest, idempotency_key: str) -> Transactions:
        if payload.sender_account_id == payload.receiver_account_id:
            raise HTTPException(status_code=400, detail="sender and receiver must be different")

        existing_tx = await ledgar_services._get_idempotent_tx(db, idempotency_key)
        if existing_tx:
            return existing_tx

        account_ids = sorted([payload.sender_account_id, payload.receiver_account_id])
        async with db.begin():
            stmt = select(Account).where(Account.id.in_(account_ids)).with_for_update()
            res = await db.execute(stmt)
            accounts = {acc.id: acc for acc in res.scalars().all()}

            if payload.sender_account_id not in accounts:
                raise HTTPException(status_code=404, detail="sender account not found")
            if payload.receiver_account_id not in accounts:
                raise HTTPException(status_code=404, detail="receiver account not found")

            sender_account = accounts[payload.sender_account_id]
            receiver_account = accounts[payload.receiver_account_id]
            if sender_account.currency != payload.currency or receiver_account.currency != payload.currency:
                raise HTTPException(status_code=400, detail="currency mismatch")
            if sender_account.status != AccountStatus.ACTIVE or receiver_account.status != AccountStatus.ACTIVE:
                raise HTTPException(status_code=400, detail="one of the accounts is not active")

            available_balance = sender_account.balance - sender_account.pending_hold_amount
            if available_balance < payload.amount:
                raise HTTPException(status_code=400, detail="insufficient funds")

            tx = Transactions(
                idempotency_key=idempotency_key,
                account_id=sender_account.id,
                amount=payload.amount,
                reference=payload.reference,
                reference_reason=payload.reference_reason,
                type=transactionType.DEBIT,
                status=TransactionStatus.COMPLETED,
                currency=payload.currency,
            )
            db.add(tx)
            await db.flush()
            debit = LedgerEntry(transaction_id=tx.id, account_id=sender_account.id, amount=payload.amount, type=transactionType.DEBIT)
            credit = LedgerEntry(transaction_id=tx.id, account_id=receiver_account.id, amount=payload.amount, type=transactionType.CREDIT)
            db.add_all([debit, credit])
            sender_account.balance -= payload.amount
            receiver_account.balance += payload.amount
            event = OutboxEvent(
                event_type="TRANSACTION_TRANSFER_COMPLETE",
                payload=json.dumps({
                    "transaction_id": str(tx.id),
                    "sender_account_id": str(sender_account.id),
                    "receiver_account_id": str(receiver_account.id),
                    "amount": str(payload.amount),
                }),
            )
            db.add(event)
            await db.refresh(tx)
            return tx

    @staticmethod
    async def _get_idempotent_tx(db: AsyncSession, idempotency_key: str):
        stmt = select(Transactions).where(Transactions.idempotency_key == idempotency_key)
        res = await db.execute(stmt)
        return res.scalars_one_or_none()




 
      

