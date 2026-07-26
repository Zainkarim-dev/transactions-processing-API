from fastapi import APIRouter
from app.api.endpoints import accounts, auth, health, holds, transactions_v2, users

router = APIRouter()
router.include_router(auth.router, prefix="/auth", tags=["Auth"])
router.include_router(health.router, prefix="/health", tags=["Health"])
router.include_router(users.router, prefix="/users", tags=["Users"])
router.include_router(accounts.router, prefix="/accounts", tags=["Accounts"])
router.include_router(holds.router, prefix="/holds", tags=["Holds"])
router.include_router(transactions_v2.router, prefix="/transactions", tags=["Transactions"])
