import logging

from redis.asyncio import Redis
from app.config import settings

logger = logging.getLogger(__name__)
redis_client = Redis.from_url(settings.redis_url, decode_responses=True)

async def rate_limit(key: str, limit: int, period: int) -> bool:
    try:
        count = await redis_client.incr(key)
        if count == 1:
            await redis_client.expire(key, period)
        return count <= limit
    except Exception:
        logger.exception("Redis rate-limit check failed")
        return True

async def cache_get(key: str):
    try:
        return await redis_client.get(key)
    except Exception:
        logger.exception("Redis cache read failed for key %s", key)
        return None

async def cache_set(key: str, value: str, ex: int):
    try:
        await redis_client.set(key, value, ex=ex)
    except Exception:
        logger.exception("Redis cache write failed for key %s", key)

async def cache_delete(key: str):
    try:
        await redis_client.delete(key)
    except Exception:
        logger.exception("Redis cache deletion failed for key %s", key)
