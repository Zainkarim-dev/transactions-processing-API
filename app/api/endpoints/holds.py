import uuid
from fastapi import APIRouter, Depends, Header
from sqlalchemy.ext.asyncio import AsyncSession
from app.schemas import HoldRequest, HoldResponse, TransactionResponse
from app.services.holds import Hold_service
from app.deps import get_db

router = APIRouter()

@router.post('', response_model=HoldResponse)
async def create_hold(
    payload: HoldRequest,
    idempotency_key: str = Header(
        ..., alias="Idempotency-Key", min_length=1, max_length=36
    ),
    db: AsyncSession = Depends(get_db),
):
    hold = await Hold_service.create_hold(db, payload, idempotency_key)
    return HoldResponse(hold_id=hold.id, status=hold.status, created_at=hold.created_at)

@router.post('/{hold_id}/capture', response_model=TransactionResponse)
async def capture_hold(hold_id: uuid.UUID, db: AsyncSession = Depends(get_db)):
    tx = await Hold_service.capture_hold(db, hold_id)
    return TransactionResponse(transaction_id=tx.id, status=tx.status, reference_reason=tx.reference_reason, created_at=tx.created_at)

@router.post('/{hold_id}/release', response_model=HoldResponse)
async def release_hold(hold_id: uuid.UUID, db: AsyncSession = Depends(get_db)):
    hold = await Hold_service.release_hold(db, hold_id)
    return HoldResponse(hold_id=hold.id, status=hold.status, created_at=hold.created_at)

@router.get('/{hold_id}', response_model=HoldResponse)
async def get_hold(hold_id: uuid.UUID, db: AsyncSession = Depends(get_db)):
    hold = await Hold_service.get_hold_by_id(db, hold_id)
    return HoldResponse(hold_id=hold.id, status=hold.status, created_at=hold.created_at)

@router.get('/account/{account_id}', response_model=list[HoldResponse])
async def get_account_holds(account_id: uuid.UUID, db: AsyncSession = Depends(get_db)):
    holds = await Hold_service.get_holds_for_account(db, account_id)
    return [HoldResponse(hold_id=hold.id, status=hold.status.value, created_at=hold.created_at) for hold in holds]
