import asyncio
from collections.abc import Iterator
from urllib.parse import urlsplit

import pytest
from redis.asyncio import Redis

async def _clean_test_redis(url: str) -> None:
    parsed_url = urlsplit(url)
    if parsed_url.hostname != "127.0.0.1" or parsed_url.port != 6380 or parsed_url.path != "/15":
        raise RuntimeError("Refusing to clean non-test redis")

    r = Redis.from_url(url)
    try:
        await r.flushdb()
    finally:
        await r.aclose()

REDIS_URL = "redis://127.0.0.1:6380/15"
@pytest.fixture
def redis_url(monkeypatch: pytest.MonkeyPatch) -> Iterator[str]:
    url = REDIS_URL
    try:
        asyncio.run(_clean_test_redis(url))
        yield url
    finally:
        asyncio.run(_clean_test_redis(url))