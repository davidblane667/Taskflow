import asyncio
from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text, make_url
from sqlalchemy.ext.asyncio import create_async_engine

from taskflow.app import create_app
from taskflow.config import get_settings
from tests.api.constants import TEST_SECRET_KEY, BOB_NAME, BOB_PASSWORD, ALLOWED_DATABASE_TEST_NAME
from tests.constants import ANN_NAME, ANN_PASSWORD
from tests.utils import clean_test_redis


def _reg_and_get_access_token(client: TestClient, name: str, password: str) -> str:
    register_response = client.post("/api/users", json={"name": name, "password": password})
    assert register_response.status_code == 201
    token_response = client.post("/api/auth/token", data={"username": name, "password": password})
    assert token_response.status_code == 200
    access_token: str = token_response.json()["access_token"]
    return access_token


async def _clean_test_db(url: str) -> None:
    parsed_url = make_url(url)
    if (
        parsed_url.host != "127.0.0.1"
        or parsed_url.port != 5433
        or parsed_url.username != "taskflow"
    ):
        raise RuntimeError("Refusing to clean non-test database")

    engine = create_async_engine(url)
    try:
        async with engine.begin() as conn:
            name = await conn.scalar(text("SELECT current_database()"))
            if name != ALLOWED_DATABASE_TEST_NAME:
                raise RuntimeError("Refusing to clean non-test database")
            await conn.execute(text("TRUNCATE TABLE tasks, users, refresh_tokens RESTART IDENTITY"))
    finally:
        await engine.dispose()


@pytest.fixture
def client(monkeypatch: pytest.MonkeyPatch) -> Iterator[TestClient]:
    monkeypatch.setenv(
        "APP_DATABASE_URL", "postgresql+asyncpg://taskflow:localdev@127.0.0.1:5433/taskflow_test"
    )
    monkeypatch.setenv("APP_SECRET_KEY", TEST_SECRET_KEY)
    monkeypatch.setenv("APP_REDIS_URL", "redis://127.0.0.1:6380/15")
    monkeypatch.setenv(
        "APP_CORS_ORIGINS",
        '["http://localhost:3000"]',
    )
    get_settings.cache_clear()
    url = get_settings().database_url
    redis_url = get_settings().redis_url

    try:
        try:
            asyncio.run(_clean_test_db(url))
            asyncio.run(clean_test_redis(redis_url))
            app = create_app()
            with TestClient(app, base_url="https://testserver") as c:
                yield c
        finally:
            asyncio.run(_clean_test_db(url))
            asyncio.run(clean_test_redis(redis_url))
    finally:
        get_settings.cache_clear()


@pytest.fixture
def ann_headers(client: TestClient) -> dict[str, str]:
    access_token = _reg_and_get_access_token(client, ANN_NAME, ANN_PASSWORD)
    return {"Authorization": f"Bearer {access_token}"}


@pytest.fixture
def bob_headers(client: TestClient) -> dict[str, str]:
    access_token = _reg_and_get_access_token(client, BOB_NAME, BOB_PASSWORD)
    return {"Authorization": f"Bearer {access_token}"}


@pytest.fixture
def ann_task(client: TestClient, ann_headers: dict[str, str]) -> int:
    response = client.post("/api/tasks", json={"title": "Deploy"}, headers=ann_headers)
    assert response.status_code == 201
    task_id: int = response.json()["id"]
    return task_id


@pytest.fixture
def ann_id(client: TestClient, ann_headers: dict[str, str]) -> int:
    response = client.get("/api/users/me", headers=ann_headers)
    assert response.status_code == 200
    user_id: int = response.json()["id"]
    return user_id


@pytest.fixture
def bob_id(client: TestClient, bob_headers: dict[str, str]) -> int:
    response = client.get("/api/users/me", headers=bob_headers)
    assert response.status_code == 200
    user_id: int = response.json()["id"]
    return user_id


@pytest.fixture
def ann_refresh_token(client: TestClient) -> str:
    register_response = client.post("/api/users", json={"name": ANN_NAME, "password": ANN_PASSWORD})
    assert register_response.status_code == 201
    auth_response = client.post(
        "/api/auth/token", data={"username": ANN_NAME, "password": ANN_PASSWORD}
    )
    assert auth_response.status_code == 200
    return auth_response.cookies["refresh_token"]
