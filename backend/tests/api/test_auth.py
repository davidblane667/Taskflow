from http.cookies import SimpleCookie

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
    assert response.json()["access_token"] != ""
    assert "refresh_token" not in response.json()
    assert response.cookies["refresh_token"] != ""
    assert response.json()["access_token"] != response.cookies["refresh_token"]
    assert "HttpOnly" in response.headers["Set-Cookie"]
    assert "Secure" in response.headers["Set-Cookie"]
    assert "SameSite=strict" in response.headers["Set-Cookie"]
    assert "Path=/auth" in response.headers["Set-Cookie"]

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

def test_refresh_token(client: TestClient, ann_refresh_token: str) -> None:
    refresh_response = client.post("/auth/refresh")
    assert refresh_response.status_code == 200
    assert refresh_response.cookies["refresh_token"] != ann_refresh_token
    new_headers = {"Authorization": f"Bearer {refresh_response.json()["access_token"]}"}
    response = client.get("/users/me", headers=new_headers)
    assert response.status_code == 200

def test_without_refresh_cookie(client: TestClient) -> None:
    response = client.post("/auth/refresh")
    assert response.status_code == 401

def test_old_refresh_token_revoked(client: TestClient, ann_refresh_token: str) -> None:
    refresh_response = client.post("/auth/refresh")
    assert refresh_response.status_code == 200
    client.cookies.clear()
    client.cookies.set(name="refresh_token", value=ann_refresh_token)
    response = client.post("/auth/refresh")
    assert response.status_code == 401

def test_revoke_all_tokens(client: TestClient, ann_refresh_token: str) -> None:
    refresh_response = client.post("/auth/refresh")
    assert refresh_response.status_code == 200
    client.cookies.clear()
    client.cookies.set(name="refresh_token", value=ann_refresh_token)
    response = client.post("/auth/refresh")
    assert response.status_code == 401
    new_refresh_token = refresh_response.cookies["refresh_token"]
    client.cookies.clear()
    client.cookies.set(name="refresh_token", value=new_refresh_token)
    response_with_new = client.post("/auth/refresh")
    assert response_with_new.status_code == 401

def test_logout(client: TestClient, ann_refresh_token: str) -> None:
    logout_response = client.post("/auth/logout")
    assert logout_response.status_code == 204
    assert "Max-Age=0" in logout_response.headers["Set-Cookie"]
    assert "Path=/auth" in logout_response.headers["Set-Cookie"]
    client.cookies.clear()
    client.cookies.set(name="refresh_token", value=ann_refresh_token)
    refresh_response = client.post("/auth/refresh")
    assert refresh_response.status_code == 401

def test_logout_with_same_token(client: TestClient, ann_refresh_token: str) -> None:
    logout_response1 = client.post("/auth/logout")
    assert logout_response1.status_code == 204
    client.cookies.clear()
    client.cookies.set(name="refresh_token", value=ann_refresh_token)
    logout_response2 = client.post("/auth/logout")
    assert logout_response2.status_code == 204

def test_logout_without_cookie(client: TestClient) -> None:
    logout_response = client.post("/auth/logout")
    assert logout_response.status_code == 204

def test_logout_with_trash_token(client: TestClient, ann_refresh_token: str) -> None:
    trash_refresh_token = generate_refresh_token()
    client.cookies.clear()
    client.cookies.set(name="refresh_token", value=trash_refresh_token)
    logout_response1 = client.post("/auth/logout")
    assert logout_response1.status_code == 204

def test_trash_refresh_token(client: TestClient, ann_refresh_token: str) -> None:
    trash_refresh_token = generate_refresh_token()
    client.cookies.clear()
    client.cookies.set(name="refresh_token", value=trash_refresh_token)
    response = client.post("/auth/refresh")
    assert response.status_code == 401

def test_expired_refresh_token(monkeypatch: pytest.MonkeyPatch, client: TestClient) -> None:
    register_response = client.post("/users", json={"name": ANN_NAME, "password": ANN_PASSWORD})
    assert register_response.status_code == 201
    monkeypatch.setenv("APP_REFRESH_TOKEN_EXPIRE_DAYS", "-1")
    get_settings.cache_clear()
    auth_response = client.post("/auth/token", data={"username": ANN_NAME, "password": ANN_PASSWORD})
    assert auth_response.status_code == 200
    expired_refresh_token = SimpleCookie(auth_response.headers["Set-Cookie"]).get("refresh_token")
    assert expired_refresh_token is not None
    client.cookies.clear()
    client.cookies.set(name="refresh_token", value=str(expired_refresh_token))
    refresh_response = client.post("/auth/refresh")
    assert refresh_response.status_code == 401