import logging

from fastapi import APIRouter
from app.config import settings
from app.redis_client import redis_client

router = APIRouter()
logger = logging.getLogger(__name__)

@router.get("")
async def health_check():
    redis_ok = False
    try:
        redis_ok = await redis_client.ping()
    except Exception:
        logger.exception("Redis health check failed")
        redis_ok = False
    return {
        "status": "ok",
        "app_name": settings.app_name,
        "redis": redis_ok,
    }
