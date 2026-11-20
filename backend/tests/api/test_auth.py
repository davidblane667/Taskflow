import pytest
from fastapi.testclient import TestClient

from taskflow.config import get_settings
from taskflow.security import generate_refresh_token
from tests.constants import ANN_PASSWORD, ANN_NAME


def test_auth(client: TestClient) -> None:
    register_response = client.post("/users", json={"name": ANN_NAME, "password": ANN_PASSWORD})
    assert register_response.status_code == 201
    response = client.post("/auth/token", data={"username": ANN_NAME, "password": ANN_PASSWORD})
    assert response.status_code == 200
    assert response.json()["token_type"] == "bearer"
    assert response.json()["access_token"] is not ''
    assert response.json()["refresh_token"] is not ''
    assert response.json()["access_token"] != response.json()["refresh_token"]

@pytest.mark.parametrize(
    ("name", "password"),
    [
        pytest.param(ANN_NAME, "87654321", id="incorrect password"),
        pytest.param("annn", ANN_PASSWORD, id="incorrect username"),
    ]
)
def test_auth_with_incorrect_form(client: TestClient, name: str, password: str) -> None:
    register_response = client.post("/users", json={"name": ANN_NAME, "password": ANN_PASSWORD})
    assert register_response.status_code == 201
    response = client.post("/auth/token", data={"username": name, "password": password})
    assert response.status_code == 401
    assert response.json()["detail"] == "Incorrect username or password"
    assert response.headers["WWW-Authenticate"] == "Bearer"

def test_refresh_token(client: TestClient, ann_tokens: dict[str, str]) -> None:
    old_refresh_token = ann_tokens["refresh_token"]
    refresh_response = client.post("/auth/refresh", json={"refresh_token": old_refresh_token})
    assert refresh_response.status_code == 200
    refresh_response_json = refresh_response.json()
    assert refresh_response_json["refresh_token"] != old_refresh_token
    new_headers = {"Authorization": f"Bearer {refresh_response_json["access_token"]}"}
    response = client.get("/users/me", headers=new_headers)
    assert response.status_code == 200

def test_old_refresh_token_revoked(client: TestClient, ann_tokens: dict[str, str]) -> None:
    old_refresh_token = ann_tokens["refresh_token"]
    refresh_response = client.post("/auth/refresh", json={"refresh_token": old_refresh_token})
    assert refresh_response.status_code == 200
    response = client.post("/auth/refresh", json={"refresh_token": old_refresh_token})
    assert response.status_code == 401

def test_revoke_all_tokens(client: TestClient, ann_tokens: dict[str, str]) -> None:
    old_refresh_token = ann_tokens["refresh_token"]
    refresh_response = client.post("/auth/refresh", json={"refresh_token": old_refresh_token})
    assert refresh_response.status_code == 200
    response = client.post("/auth/refresh", json={"refresh_token": old_refresh_token})
    assert response.status_code == 401
    new_refresh_token = refresh_response.json()["refresh_token"]
    response_with_new = client.post("/auth/refresh", json={"refresh_token": new_refresh_token})
    assert response_with_new.status_code == 401

def test_logout(client: TestClient, ann_tokens: dict[str, str]) -> None:
    logout_response = client.post("/auth/logout", json={"refresh_token": ann_tokens["refresh_token"]})
    assert logout_response.status_code == 204
    refresh_response = client.post("/auth/refresh", json={"refresh_token": ann_tokens["refresh_token"]})
    assert refresh_response.status_code == 401

def test_logout_with_same_token(client: TestClient, ann_tokens: dict[str, str]) -> None:
    logout_response1 = client.post("/auth/logout", json={"refresh_token": ann_tokens["refresh_token"]})
    assert logout_response1.status_code == 204
    logout_response2 = client.post("/auth/logout", json={"refresh_token": ann_tokens["refresh_token"]})
    assert logout_response2.status_code == 204

def test_logout_with_trash_token(client: TestClient, ann_tokens: dict[str, str]) -> None:
    trash_refresh_token = generate_refresh_token()
    logout_response1 = client.post("/auth/logout", json={"refresh_token": trash_refresh_token})
    assert logout_response1.status_code == 204

def test_trash_refresh_token(client: TestClient, ann_tokens: dict[str, str]) -> None:
    trash_refresh_token = generate_refresh_token()
    response = client.post("/auth/refresh", json={"refresh_token": trash_refresh_token})
    assert response.status_code == 401

def test_expired_refresh_token(monkeypatch: pytest.MonkeyPatch, client: TestClient) -> None:
    register_response = client.post("/users", json={"name": ANN_NAME, "password": ANN_PASSWORD})
    assert register_response.status_code == 201
    monkeypatch.setenv("APP_REFRESH_TOKEN_EXPIRE_DAYS", "-1")
    get_settings.cache_clear()
    token_response = client.post("/auth/token", data={"username": ANN_NAME, "password": ANN_PASSWORD})
    assert token_response.status_code == 200
    expired_refresh_token = token_response.json()["refresh_token"]
    refresh_response = client.post("/auth/refresh", json={"refresh_token": expired_refresh_token})
    assert refresh_response.status_code == 401