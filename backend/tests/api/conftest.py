from collections.abc import Iterator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from taskflow.main import app
from taskflow.config import get_settings
from tests.api.constants import TEST_SECRET_KEY, BOB_NAME, BOB_PASSWORD
from tests.constants import ANN_NAME, ANN_PASSWORD

def _reg_and_auth_user(client: TestClient, name: str, password: str) -> dict[str, str]:
    register_response = client.post("/users", json={"name": name, "password": password})
    assert register_response.status_code == 201
    token_response = client.post("/auth/token", data={"username": name, "password": password})
    assert token_response.status_code == 200
    tokens: dict[str, str] = token_response.json()
    return tokens

@pytest.fixture
def client(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> Iterator[TestClient]:
    monkeypatch.setenv("APP_DATABASE_URL", f"sqlite+aiosqlite:///{tmp_path / 'test.db'}")
    monkeypatch.setenv("APP_SECRET_KEY", TEST_SECRET_KEY)
    get_settings.cache_clear()
    with TestClient(app) as c:
        yield c
    get_settings.cache_clear()

@pytest.fixture
def ann_headers(client: TestClient) -> dict[str, str]:
    tokens = _reg_and_auth_user(client, ANN_NAME, ANN_PASSWORD)
    return {"Authorization": f"Bearer {tokens["access_token"]}"}

@pytest.fixture
def bob_headers(client: TestClient) -> dict[str, str]:
    tokens = _reg_and_auth_user(client, BOB_NAME, BOB_PASSWORD)
    return {"Authorization": f"Bearer {tokens["access_token"]}"}

@pytest.fixture
def ann_task(client: TestClient, ann_headers: dict[str, str]) -> int:
    response = client.post("/tasks", json={"title": "Deploy"}, headers=ann_headers)
    assert response.status_code == 201
    task_id: int = response.json()["id"]
    return task_id

@pytest.fixture
def ann_id(client: TestClient, ann_headers: dict[str, str]) -> int:
    response = client.get("/users/me", headers=ann_headers)
    assert response.status_code == 200
    user_id: int = response.json()["id"]
    return user_id

@pytest.fixture
def bob_id(client: TestClient, bob_headers: dict[str, str]) -> int:
    response = client.get("/users/me", headers=bob_headers)
    assert response.status_code == 200
    user_id: int = response.json()["id"]
    return user_id

@pytest.fixture
def ann_tokens(client: TestClient) -> dict[str, str]:
    return _reg_and_auth_user(client, ANN_NAME, ANN_PASSWORD)