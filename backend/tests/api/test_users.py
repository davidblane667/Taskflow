from datetime import timedelta

from fastapi.testclient import TestClient

from taskflow.security import create_access_token
from tests.api.constants import TEST_SECRET_KEY
from tests.constants import ANN_PASSWORD, ANN_NAME


def test_create_user(client: TestClient) -> None:
    response = client.post("/users", json={"name": ANN_NAME, "password": ANN_PASSWORD})
    assert response.status_code == 201
    assert response.json() == {"id": 1, "name": ANN_NAME}

def test_create_user_with_same_name(client: TestClient) -> None:
    client.post("/users", json={"name": ANN_NAME, "password": ANN_PASSWORD})
    response = client.post("/users", json={"name": ANN_NAME, "password": ANN_PASSWORD})
    assert response.status_code == 409
    assert response.json() == {"detail": f"user '{ANN_NAME}' already exists"}

def test_create_user_with_incorrect_password(client: TestClient) -> None:
    response = client.post("/users", json={"name": ANN_NAME, "password": "1234"})
    assert response.status_code == 422

def test_user_stats_with_no_task(client: TestClient, ann_id: int) -> None:
    task_id = client.post(f"/users/{ann_id}/tasks", json={"title": "Deploy"}).json()["id"]
    client.post(f"/users/{ann_id}/tasks", json={"title": "Fix bug"})
    client.patch(f"/tasks/{task_id}", json={"done": True})
    client.post("/users", json={"name": "bob", "password": ANN_PASSWORD})
    response = client.get("/users/stats")
    assert response.status_code == 200
    assert response.json() == [{"name": ANN_NAME, "total": 2, "open": 1}, {"name": "bob", "total": 0, "open": 0}]

def test_isolate_bd(client: TestClient) -> None:
    response = client.get("/users/stats")
    assert response.status_code == 200
    assert response.json() == []

def test_users_me_with_correct_token(client: TestClient, ann_headers: dict[str, str]) -> None:
    response = client.get("/users/me", headers=ann_headers)
    assert response.status_code == 200
    assert response.json() == {"id": 1, "name": ANN_NAME}

def test_users_me_without_token(client: TestClient) -> None:
    response = client.get("/users/me")
    assert response.status_code == 401
    assert response.json() == {"detail": "Not authenticated"}

def test_users_me_with_incorrect_token(client: TestClient) -> None:
    response = client.get("/users/me", headers={"Authorization": "Bearer abc"})
    assert response.status_code == 401
    assert response.json() == {"detail": "Could not validate credentials"}

def test_users_me_with_expired_token(client: TestClient, ann_headers: dict[str, str]) -> None:
    expired_token = create_access_token(1, TEST_SECRET_KEY, timedelta(seconds=-1))
    response = client.get("/users/me", headers={"Authorization": f"Bearer {expired_token}"})
    assert response.status_code == 401
    assert response.json() == {"detail": "Could not validate credentials"}