import uuid
from fastapi import HTTPException, Depends, APIRouter
from app.deps import get_db
from sqlalchemy.ext.asyncio import AsyncSession
from app.schemas import AccountCreate, AccountResponse, UpdateAccountRequestStatus
from app.services import AccountService
from app.models import AccountStatus
from app.redis_client import redis_client

router = APIRouter()

@router.post("", response_model=AccountResponse)
async def create_account(payload: AccountCreate, db: AsyncSession = Depends(get_db)):
    account = await AccountService.create_account(db, payload)
    return AccountResponse(
        id=account.id,
        user_id=account.user_id,
        currency=account.currency,
        balance=account.balance,
        available_balance=account.balance - account.pending_hold_amount,
        status=account.status,
        created_at=account.created_at,
    )

@router.get("/user/{user_id}", response_model=list[AccountResponse])
async def get_user_accounts(user_id: uuid.UUID, db: AsyncSession = Depends(get_db)):
    accounts = await AccountService.get_accounts_for_user(db, user_id)
    return [
        AccountResponse(
            id=account.id,
            user_id=account.user_id,
            currency=account.currency,
            balance=account.balance,
            available_balance=account.balance - account.pending_hold_amount,
            status=account.status,
            created_at=account.created_at,
        )
        for account in accounts
    ]

@router.get("/{account_id}", response_model=AccountResponse)
async def get_account(account_id: uuid.UUID, db: AsyncSession = Depends(get_db)):
    cache_key = f"account:{account_id}"
    cached = None
    try:
        cached = await redis_client.get(cache_key)
    except Exception:
        cached = None

    if cached:
        return AccountResponse.model_validate_json(cached)

    account = await AccountService.get_account_by_id(db, account_id)
    response = AccountResponse(
        id=account.id,
        user_id=account.user_id,
        currency=account.currency,
        balance=account.balance,
        available_balance=account.balance - account.pending_hold_amount,
        status=account.status,
        created_at=account.created_at,
    )

    try:
        await redis_client.set(cache_key, response.model_dump_json(), ex=60)
    except Exception:
        pass

    return response

@router.patch("/{account_id}", response_model=AccountResponse)
async def update_account_status(account_id: uuid.UUID, payload: UpdateAccountRequestStatus, db: AsyncSession = Depends(get_db)):
    account = await AccountService.update_account_status(db, account_id, payload.status)
    try:
        await redis_client.delete(f"account:{account_id}")
    except Exception:
        pass
    return AccountResponse(
        id=account.id,
        user_id=account.user_id,
        currency=account.currency,
        balance=account.balance,
        available_balance=account.balance - account.pending_hold_amount,
        status=account.status,
        created_at=account.created_at,
    )

@router.delete("/{account_id}", response_model=AccountResponse)
async def delete_account(account_id: uuid.UUID, db: AsyncSession = Depends(get_db)):
    account = await AccountService.delete_account(db, account_id)
    try:
        await redis_client.delete(f"account:{account_id}")
        await redis_client.delete(f"user:{account.user_id}:dashboard")
    except Exception:
        pass
    return AccountResponse(
        id=account.id,
        user_id=account.user_id,
        currency=account.currency,
        balance=account.balance,
        available_balance=account.balance - account.pending_hold_amount,
        status=account.status,
        created_at=account.created_at,
    )
        