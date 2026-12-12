import asyncio
import logging

import pytest
from redis.asyncio import Redis

from taskflow.ratelimit import Decision, RedisRateLimiter


async def make_n_tries(url: str, key: str, limit: int, window: int) -> list[Decision]:
    async def inside_coro() -> Decision:
        async with Redis.from_url(url=url, decode_responses=True) as redis:
            rate_limiter = RedisRateLimiter(redis)
            return await rate_limiter.hit(key=key, limit=limit, window=window)

    return list(await asyncio.gather(*[inside_coro() for _ in range(limit + 1)]))


def test_ratelimit(redis_url: str) -> None:
    limit = 5
    window = 60
    results = asyncio.run(make_n_tries(url=redis_url, key="test:key", limit=limit, window=window))
    allowed_results = [result for result in results if result.allowed]
    not_allowed_results = [result for result in results if not result.allowed]
    assert len(allowed_results) == limit
    assert len(not_allowed_results) == 1
    assert not_allowed_results[0].retry_after == window


def test_not_allowed_has_no_space(redis_url: str) -> None:
    limit = 5
    window = 1
    key = "test:key"
    asyncio.run(make_n_tries(url=redis_url, key=key, limit=limit, window=window))

    async def check_redis() -> int:
        async with Redis.from_url(url=redis_url, decode_responses=True) as redis:
            return await redis.zcard(key)

    count = asyncio.run(check_redis())
    assert count == limit


def test_allowed_again_after_window(redis_url: str) -> None:
    limit = 5
    window = 1
    key = "test:key"
    asyncio.run(make_n_tries(url=redis_url, key=key, limit=limit, window=window))

    async def check_allowed_after() -> Decision:
        await asyncio.sleep(window)
        async with Redis.from_url(url=redis_url, decode_responses=True) as redis:
            rate_limiter = RedisRateLimiter(redis)
            return await rate_limiter.hit(key=key, limit=limit, window=window)

    decision_after = asyncio.run(check_allowed_after())
    assert decision_after.allowed


def test_key_has_ttl(redis_url: str) -> None:
    limit = 5
    window = 1
    key = "test:key"

    async def scenario() -> int:
        async with Redis.from_url(url=redis_url, decode_responses=True) as redis:
            rate_limiter = RedisRateLimiter(redis)
            await rate_limiter.hit(key=key, limit=limit, window=window)
            return await redis.ttl(key)

    ttl = asyncio.run(scenario())
    assert ttl == window


def test_fail_open_redis(caplog: pytest.LogCaptureFixture) -> None:
    caplog.set_level(logging.WARNING, logger="taskflow.ratelimit")
    limit = 5
    window = 1
    key = "test:key"
    unknown_redis_url = "redis://127.0.0.1:6399/0"

    async def scenario() -> Decision:
        async with Redis.from_url(url=unknown_redis_url, decode_responses=True) as redis:
            rate_limiter = RedisRateLimiter(redis)
            return await rate_limiter.hit(key=key, limit=limit, window=window)

    result = asyncio.run(scenario())
    assert result.allowed
    records = [record for record in caplog.records if record.name == "taskflow.ratelimit"]
    assert len(records) == 1
    assert records[0].levelname == "WARNING"
    assert records[0].name == "taskflow.ratelimit"
