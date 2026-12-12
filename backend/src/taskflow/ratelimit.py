import logging
import math
import time
import uuid
from dataclasses import dataclass
from typing import Protocol

from redis import RedisError
from redis.asyncio import Redis

log = logging.getLogger("taskflow.ratelimit")


@dataclass(frozen=True)
class Decision:
    allowed: bool
    retry_after: int


class RateLimiter(Protocol):
    async def hit(self, key: str, limit: int, window: int) -> Decision: ...


class RedisRateLimiter:
    def __init__(self, redis: Redis) -> None:
        self.redis = redis

    async def hit(self, key: str, limit: int, window: int) -> Decision:
        try:
            async with self.redis.pipeline(transaction=True) as pipe:
                score = time.time()
                member = uuid.uuid4().hex
                pipe.zadd(key, {member: score})
                pipe.zremrangebyscore(key, "-inf", score - window)
                pipe.expire(key, window)
                pipe.zcard(key)
                pipe.zrange(key, 0, 0, withscores=True)
                results = await pipe.execute()
        except RedisError as exc:
            log.warning("redis error: %s", exc)
            return Decision(allowed=True, retry_after=0)
        count: int
        old_member: list[tuple[str, float]]
        _, _, _, count, old_member = results

        if count > limit:
            try:
                await self.redis.zrem(key, member)
            except RedisError as exc:
                log.warning("redis error: %s", exc)
            return Decision(allowed=False, retry_after=math.ceil(old_member[0][1] + window - score))
        return Decision(allowed=True, retry_after=0)
