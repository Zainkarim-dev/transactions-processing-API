import asyncio
import logging
from unittest.mock import AsyncMock, patch

from app.redis_client import cache_get, redis_client


def test_cache_read_failure_is_logged_and_degrades_to_miss(caplog):
    with patch.object(redis_client, "get", new_callable=AsyncMock) as redis_get:
        redis_get.side_effect = ConnectionError("Redis unavailable")
        with caplog.at_level(logging.ERROR):
            result = asyncio.run(cache_get("account:test"))

    assert result is None
    assert "Redis cache read failed for key account:test" in caplog.text
