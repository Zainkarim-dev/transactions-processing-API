import uuid
from fastapi import APIRouter, Depends, Header, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from app.schemas import AccountResponse, DebitRequest, TransactionDetailResponse, TransactionRequest, TransactionResponse
from app.deps import get_db
from app.models import Accounts, Transactions, transactionType, TransactionStatus, AccountStatus
import uuid

router = APIRouter()

@router.post('/deposit', response_model=TransactionResponse)
async def deposit(payload: DebitRequest, idempotency_key: str = Header(..., alias="Idempotency-Key"), db: AsyncSession = Depends(get_db)):
    stmt = select(Accounts).where(Accounts.id == payload.account_id)
    res = await db.execute(stmt)
    account = res.scalars().one_or_none()
    if not account:
        raise HTTPException(status_code=404, detail="Account not found")
    if account.status != AccountStatus.ACTIVE.value:
        raise HTTPException(status_code=400, detail="Account not active")
    if account.currency != payload.currency:
        raise HTTPException(status_code=400, detail="Currency mismatch")
    tx = Transactions(
        idempotency_key=idempotency_key,
        account_id=account.id,
        amount=payload.amount,
        type=transactionType.CREDIT.value,
        status=TransactionStatus.COMPLETED.value,
        currency=payload.currency,
        reference=str(uuid.uuid4()),
        reference_reason=payload.reference_reason,
    )
    db.add(tx)
    account.balance += payload.amount
    await db.commit()
    await db.refresh(tx)
    return TransactionResponse(transaction_id=tx.id, status=tx.status, reference_reason=tx.reference_reason, created_at=tx.created_at)

@router.post('/transfer', response_model=TransactionResponse)
async def transfer(payload: TransactionRequest, idempotency_key: str = Header(..., alias="Idempotency-Key"), db: AsyncSession = Depends(get_db)):
    stmt = select(Accounts).where(Accounts.id.in_([payload.sender_account_id, payload.receiver_account_id]))
    res = await db.execute(stmt)
    accounts = {account.id: account for account in res.scalars().all()}
    if payload.sender_account_id not in accounts or payload.receiver_account_id not in accounts:
        raise HTTPException(status_code=404, detail="Sender or receiver account not found")
    sender = accounts[payload.sender_account_id]
    receiver = accounts[payload.receiver_account_id]
    if sender.currency != payload.currency or receiver.currency != payload.currency:
        raise HTTPException(status_code=400, detail="Currency mismatch")
    available_balance = sender.balance - sender.pending_hold_amount
    if available_balance < payload.amount:
        raise HTTPException(status_code=400, detail="Insufficient balance")
    tx = Transactions(
        idempotency_key=idempotency_key,
        account_id=sender.id,
        amount=payload.amount,
        type=transactionType.DEBIT.value,
        status=TransactionStatus.COMPLETED.value,
        currency=payload.currency,
        reference=payload.reference,
        reference_reason=payload.reference_reason,
    )
    db.add(tx)
    sender.balance -= payload.amount
    receiver.balance += payload.amount
    await db.commit()
    await db.refresh(tx)
    return TransactionResponse(transaction_id=tx.id, status=tx.status, reference_reason=tx.reference_reason, created_at=tx.created_at)

@router.get('/{transaction_id}', response_model=TransactionDetailResponse)
async def get_transaction(transaction_id: uuid.UUID, db: AsyncSession = Depends(get_db)):
    stmt = select(Transactions).where(Transactions.id == transaction_id)
    res = await db.execute(stmt)
    tx = res.scalars().one_or_none()
    if not tx:
        raise HTTPException(status_code=404, detail="Transaction not found")
    return TransactionDetailResponse(
        transaction_id=tx.id,
        account_id=tx.account_id,
        amount=tx.amount,
        type=tx.type,
        status=tx.status,
        currency=tx.currency,
        reference=tx.reference,
        reference_reason=tx.reference_reason,
        created_at=tx.created_at,
    )

@router.get('/account/{account_id}', response_model=list[TransactionDetailResponse])
async def get_account_transactions(account_id: uuid.UUID, limit: int = Query(20, ge=1, le=100), db: AsyncSession = Depends(get_db)):
    stmt = select(Transactions).where(Transactions.account_id == account_id).order_by(Transactions.created_at.desc()).limit(limit)
    res = await db.execute(stmt)
    txs = res.scalars().all()
    return [
        TransactionDetailResponse(
            transaction_id=tx.id,
            account_id=tx.account_id,
            amount=tx.amount,
            type=tx.type,
            status=tx.status,
            currency=tx.currency,
            reference=tx.reference,
            reference_reason=tx.reference_reason,
            created_at=tx.created_at,
        )
        for tx in txs
    ]

@router.get('/search', response_model=list[TransactionDetailResponse])
async def search_transactions(reference: str | None = None, account_id: uuid.UUID | None = None, db: AsyncSession = Depends(get_db)):
    stmt = select(Transactions)
    if reference:
        stmt = stmt.where(Transactions.reference == reference)
    if account_id:
        stmt = stmt.where(Transactions.account_id == account_id)
    stmt = stmt.order_by(Transactions.created_at.desc()).limit(50)
    res = await db.execute(stmt)
    txs = res.scalars().all()
    return [
        TransactionDetailResponse(
            transaction_id=tx.id,
            account_id=tx.account_id,
            amount=tx.amount,
            type=tx.type,
            status=tx.status,
            currency=tx.currency,
            reference=tx.reference,
            reference_reason=tx.reference_reason,
            created_at=tx.created_at,
        )
        for tx in txs
    ]

@router.get('/accounts/{account_id}', response_model=AccountResponse)
async def get_account(account_id: uuid.UUID, db: AsyncSession = Depends(get_db)):
    stmt = select(Accounts).where(Accounts.id == account_id)
    res = await db.execute(stmt)
    account = res.scalars_one_or_none()
    if not account:
        raise HTTPException(status_code=404, detail="Account not found")
    return AccountResponse(
        id=account.id,
        user_id=account.user_id,
        currency=account.currency,
        balance=account.balance,
        available_balance=account.balance - account.pending_hold_amount,
        status=account.status,
        created_at=account.created_at,
    )
