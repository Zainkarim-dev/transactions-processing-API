from redis.asyncio import Redis
from app.config import settings

redis_client = Redis.from_url(settings.redis_url, decode_responses=True)

async def rate_limit(key: str, limit: int, period: int) -> bool:
    try:
        count = await redis_client.incr(key)
        if count == 1:
            await redis_client.expire(key, period)
        return count <= limit
    except Exception:
        return True

async def cache_get(key: str):
    try:
        return await redis_client.get(key)
    except Exception:
        return None

async def cache_set(key: str, value: str, ex: int):
    try:
        await redis_client.set(key, value, ex=ex)
    except Exception:
        pass

async def cache_delete(key: str):
    try:
        await redis_client.delete(key)
    except Exception:
        pass
