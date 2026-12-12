import asyncio
from collections.abc import Iterator

import pytest

from tests.utils import clean_test_redis

REDIS_URL = "redis://127.0.0.1:6380/15"


@pytest.fixture
def redis_url() -> Iterator[str]:
    url = REDIS_URL
    try:
        asyncio.run(clean_test_redis(url))
        yield url
    finally:
        asyncio.run(clean_test_redis(url))
