from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.ext.asyncio import AsyncSession
from app.schemas import AccountResponse, UserCreate, UserDashboardResponse, UserResponse
from app.services.user_service import UserService
from app.deps import get_db
from app.redis_client import redis_client, cache_get, cache_set, rate_limit

router = APIRouter()

def get_client_ip(request: Request) -> str:
    forwarded = request.headers.get("x-forwarded-for")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.client.host if request.client else "unknown"


@router.post("", response_model=UserResponse)
async def create_user(payload: UserCreate, request: Request, db: AsyncSession = Depends(get_db)):
    client_ip = get_client_ip(request)
    if not await rate_limit(f"rate:user_create:{client_ip}", 5, 60):
        raise HTTPException(status_code=429, detail="Too many account creation attempts. Try again later.")

    cache_key = f"user:create:email:{payload.email}"
    cached = await cache_get(cache_key)
    if cached:
        return UserResponse.model_validate_json(cached)

    existing_user = await UserService.get_user_by_email(db, payload.email)
    if existing_user:
        raise HTTPException(status_code=400, detail="Email already registered")

    user = await UserService.create_user(db, payload)
    response = UserResponse(
        id=user.id,
        name=user.name,
        email=user.email,
        created_at=user.created_at,
        is_active=user.is_active,
    )
    await cache_set(cache_key, response.model_dump_json(), ex=300)
    return response

@router.get("/{user_id}", response_model=UserResponse)
async def get_user(user_id: str, db: AsyncSession = Depends(get_db)):
    user = await UserService.get_user_by_id(db, user_id)
    return UserResponse(
        id=user.id,
        name=user.name,
        email=user.email,
        created_at=user.created_at,
        is_active=user.is_active,
    )

@router.get("/{user_id}/dashboard", response_model=UserDashboardResponse)
async def get_user_dashboard(user_id: str, db: AsyncSession = Depends(get_db)):
    cache_key = f"user:{user_id}:dashboard"
    cached = None
    try:
        cached = await redis_client.get(cache_key)
    except Exception:
        cached = None

    if cached:
        return UserDashboardResponse.model_validate_json(cached)

    user, accounts = await UserService.get_user_dashboard(db, user_id)
    total_net_worth = sum(account.balance for account in accounts)
    dashboard = UserDashboardResponse(
        user_id=user.id,
        name=user.name,
        email=user.email,
        total_net_worth=total_net_worth,
        accounts=[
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
        ],
    )

    try:
        await redis_client.set(cache_key, dashboard.model_dump_json(), ex=120)
    except Exception:
        pass

    return dashboard

@router.delete("/{user_id}", response_model=UserResponse)
async def delete_user(user_id: str, db: AsyncSession = Depends(get_db)):
    user = await UserService.delete_user(db, user_id)
    try:
        await redis_client.delete(f"user:{user_id}:dashboard")
    except Exception:
        pass
    return UserResponse(
        id=user.id,
        name=user.name,
        email=user.email,
        created_at=user.created_at,
        is_active=user.is_active,
    )
