import uuid

from fastapi import APIRouter, Depends, Header, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.schemas import (
    AccountResponse,
    DebitRequest,
    TransactionDetailResponse,
    TransactionRequest,
    TransactionResponse,
)
from app.deps import get_db
from app.models import (
    AccountStatus,
    Accounts,
    LedgerEntry,
    TransactionStatus,
    Transactions,
    transactionType,
)

router = APIRouter()

async def _get_transaction_by_idempotency_key(
    db: AsyncSession, idempotency_key: str
) -> Transactions | None:
    result = await db.execute(
        select(Transactions).where(Transactions.idempotency_key == idempotency_key)
    )
    return result.scalars().one_or_none()


def _transaction_response(tx: Transactions) -> TransactionResponse:
    return TransactionResponse(
        transaction_id=tx.id,
        status=tx.status,
        reference_reason=tx.reference_reason,
        created_at=tx.created_at,
    )


async def _recover_idempotent_transaction(
    db: AsyncSession, idempotency_key: str
) -> Transactions | None:
    await db.rollback()
    return await _get_transaction_by_idempotency_key(db, idempotency_key)


@router.post("/deposit", response_model=TransactionResponse)
async def deposit(
    payload: DebitRequest,
    idempotency_key: str = Header(
        ..., alias="Idempotency-Key", min_length=1, max_length=36
    ),
    db: AsyncSession = Depends(get_db),
):
    try:
        async with db.begin():
            tx = await _get_transaction_by_idempotency_key(db, idempotency_key)
            if tx is None:
                result = await db.execute(
                    select(Accounts)
                    .where(Accounts.id == payload.account_id)
                    .with_for_update()
                )
                account = result.scalars().one_or_none()
                if account is None:
                    raise HTTPException(status_code=404, detail="Account not found")

                tx = await _get_transaction_by_idempotency_key(db, idempotency_key)
                if tx is None:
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
                    await db.flush()
                    db.add(
                        LedgerEntry(
                            transaction_id=tx.id,
                            account_id=account.id,
                            amount=payload.amount,
                            type=transactionType.CREDIT.value,
                        )
                    )
    except IntegrityError:
        tx = await _recover_idempotent_transaction(db, idempotency_key)
        if tx is None:
            raise

    return _transaction_response(tx)


@router.post("/transfer", response_model=TransactionResponse)
async def transfer(
    payload: TransactionRequest,
    idempotency_key: str = Header(
        ..., alias="Idempotency-Key", min_length=1, max_length=36
    ),
    db: AsyncSession = Depends(get_db),
):
    if payload.sender_account_id == payload.receiver_account_id:
        raise HTTPException(
            status_code=400, detail="Sender and receiver accounts must be different"
        )
    if payload.idempotency_key != idempotency_key:
        raise HTTPException(status_code=400, detail="Idempotency key mismatch")

    try:
        async with db.begin():
            tx = await _get_transaction_by_idempotency_key(db, idempotency_key)
            if tx is None:
                accounts = {}
                account_ids = sorted(
                    {payload.sender_account_id, payload.receiver_account_id},
                    key=lambda account_id: account_id.int,
                )
                for account_id in account_ids:
                    result = await db.execute(
                        select(Accounts)
                        .where(Accounts.id == account_id)
                        .with_for_update()
                    )
                    account = result.scalars().one_or_none()
                    if account is not None:
                        accounts[account_id] = account

                if payload.sender_account_id not in accounts:
                    raise HTTPException(
                        status_code=404, detail="Sender account not found"
                    )
                if payload.receiver_account_id not in accounts:
                    raise HTTPException(
                        status_code=404, detail="Receiver account not found"
                    )

                tx = await _get_transaction_by_idempotency_key(db, idempotency_key)
                if tx is None:
                    sender = accounts[payload.sender_account_id]
                    receiver = accounts[payload.receiver_account_id]
                    if (
                        sender.currency != payload.currency
                        or receiver.currency != payload.currency
                    ):
                        raise HTTPException(status_code=400, detail="Currency mismatch")
                    if (
                        sender.status != AccountStatus.ACTIVE.value
                        or receiver.status != AccountStatus.ACTIVE.value
                    ):
                        raise HTTPException(
                            status_code=400, detail="One of the accounts is not active"
                        )
                    available_balance = sender.balance - sender.pending_hold_amount
                    if available_balance < payload.amount:
                        raise HTTPException(
                            status_code=400, detail="Insufficient balance"
                        )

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
                    await db.flush()
                    db.add_all(
                        [
                            LedgerEntry(
                                transaction_id=tx.id,
                                account_id=sender.id,
                                amount=payload.amount,
                                type=transactionType.DEBIT.value,
                            ),
                            LedgerEntry(
                                transaction_id=tx.id,
                                account_id=receiver.id,
                                amount=payload.amount,
                                type=transactionType.CREDIT.value,
                            ),
                        ]
                    )
    except IntegrityError:
        tx = await _recover_idempotent_transaction(db, idempotency_key)
        if tx is None:
            raise

    return _transaction_response(tx)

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
    account = res.scalars().one_or_none()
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
