from collections.abc import Iterator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from taskflow.main import app
from taskflow.config import get_settings


@pytest.fixture
def client(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> Iterator[TestClient]:
    monkeypatch.setenv("APP_DATABASE_URL", f"sqlite+aiosqlite:///{tmp_path / 'test.db'}")
    get_settings.cache_clear()
    with TestClient(app) as c:
        yield c
    get_settings.cache_clear()

@pytest.fixture
def ann_id(client: TestClient) -> int:
    response = client.post("/users", json={"name": "ann"})
    assert response.status_code == 201
    user_id: int = response.json()["id"]
    return user_id