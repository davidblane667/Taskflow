from urllib.parse import urlsplit

from redis.asyncio import Redis


async def clean_test_redis(url: str) -> None:
    parsed_url = urlsplit(url)
    if parsed_url.hostname != "127.0.0.1" or parsed_url.port != 6380 or parsed_url.path != "/15":
        raise RuntimeError("Refusing to clean non-test redis")

    r = Redis.from_url(url)
    try:
        await r.flushdb()
    finally:
        await r.aclose()
