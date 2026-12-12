import asyncio
from datetime import timedelta
from http.cookies import SimpleCookie

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from taskflow.config import get_settings
from taskflow.errors import AuthError
from taskflow.repository import SqlAlchemyRepository
from taskflow.security import generate_refresh_token
from taskflow.service import MainService
from tests.api.constants import BOB_NAME, BOB_PASSWORD
from tests.constants import ANN_NAME, ANN_PASSWORD


def test_auth(client: TestClient) -> None:
    register_response = client.post("/api/users", json={"name": ANN_NAME, "password": ANN_PASSWORD})
    assert register_response.status_code == 201
    response = client.post("/api/auth/token", data={"username": ANN_NAME, "password": ANN_PASSWORD})
    assert response.status_code == 200
    assert response.json()["token_type"] == "bearer"
    assert response.json()["access_token"] != ""
    assert "refresh_token" not in response.json()
    assert response.cookies["refresh_token"] != ""
    assert response.json()["access_token"] != response.cookies["refresh_token"]
    assert "HttpOnly" in response.headers["Set-Cookie"]
    assert "Secure" in response.headers["Set-Cookie"]
    assert "SameSite=strict" in response.headers["Set-Cookie"]
    assert "Path=/api/auth" in response.headers["Set-Cookie"]


def test_auth_ratelimit(client: TestClient) -> None:
    register_response = client.post("/api/users", json={"name": ANN_NAME, "password": ANN_PASSWORD})
    assert register_response.status_code == 201
    settings = get_settings()
    pair_limit = settings.login_pair_limit
    responses = [
        client.post("/api/auth/token", data={"username": ANN_NAME, "password": ANN_PASSWORD})
        for _ in range(pair_limit + 1)
    ]
    success_responses = [response for response in responses if response.status_code == 200]
    error_responses = [response for response in responses if response.status_code == 429]
    assert len(success_responses) == pair_limit
    assert len(error_responses) == 1
    error_response = error_responses[0]
    retry_after = int(error_response.headers["Retry-After"])
    assert 0 < retry_after <= settings.login_window_seconds
    assert error_response.json()["detail"] == "Too many requests"


def test_auth_ratelimit_with_upper_login(client: TestClient) -> None:
    register_response = client.post("/api/users", json={"name": ANN_NAME, "password": ANN_PASSWORD})
    assert register_response.status_code == 201
    pair_limit = get_settings().login_pair_limit
    responses = [
        client.post("/api/auth/token", data={"username": ANN_NAME, "password": ANN_PASSWORD})
        for _ in range(pair_limit)
    ]
    success_responses = [response for response in responses if response.status_code == 200]
    assert len(success_responses) == pair_limit
    response_with_upper_login = client.post(
        "/api/auth/token", data={"username": ANN_NAME.upper(), "password": ANN_PASSWORD}
    )
    assert response_with_upper_login.status_code == 429


def test_auth_ratelimit_with_wrong_password(client: TestClient) -> None:
    register_response = client.post("/api/users", json={"name": ANN_NAME, "password": ANN_PASSWORD})
    assert register_response.status_code == 201
    pair_limit = get_settings().login_pair_limit
    responses = [
        client.post("/api/auth/token", data={"username": ANN_NAME, "password": "87654321"})
        for _ in range(pair_limit)
    ]
    error_responses = [response for response in responses if response.status_code == 401]
    assert len(error_responses) == pair_limit
    response_with_correct_password = client.post(
        "/api/auth/token", data={"username": ANN_NAME, "password": ANN_PASSWORD}
    )
    assert response_with_correct_password.status_code == 429


def test_auth_pair_ratelimit_for_other_user(client: TestClient) -> None:
    ann_reg_response = client.post("/api/users", json={"name": ANN_NAME, "password": ANN_PASSWORD})
    assert ann_reg_response.status_code == 201
    bob_reg_response = client.post("/api/users", json={"name": BOB_NAME, "password": BOB_PASSWORD})
    assert bob_reg_response.status_code == 201
    pair_limit = get_settings().login_pair_limit
    responses = [
        client.post("/api/auth/token", data={"username": ANN_NAME, "password": ANN_PASSWORD})
        for _ in range(pair_limit + 1)
    ]
    success_responses = [response for response in responses if response.status_code == 200]
    error_responses = [response for response in responses if response.status_code == 429]
    assert len(success_responses) == pair_limit
    assert len(error_responses) == 1
    bob_auth_response = client.post(
        "/api/auth/token", data={"username": BOB_NAME, "password": BOB_PASSWORD}
    )
    assert bob_auth_response.status_code == 200


def test_auth_ip_ratelimit(client: TestClient) -> None:
    ip_limit = get_settings().login_ip_limit
    responses = [
        client.post("/api/auth/token", data={"username": f"user_{count}", "password": "12345678"})
        for count in range(ip_limit + 1)
    ]
    unknown_user_responses = [response for response in responses if response.status_code == 401]
    ratelimit_responses = [response for response in responses if response.status_code == 429]
    assert len(unknown_user_responses) == ip_limit
    assert len(ratelimit_responses) == 1


def test_auth_ip_ratelimit_with_other_ip(client: TestClient) -> None:
    ip_limit = get_settings().login_ip_limit
    responses = [
        client.post("/api/auth/token", data={"username": f"user_{count}", "password": "12345678"})
        for count in range(ip_limit + 1)
    ]
    unknown_user_responses = [response for response in responses if response.status_code == 401]
    ratelimit_responses = [response for response in responses if response.status_code == 429]
    assert len(unknown_user_responses) == ip_limit
    assert len(ratelimit_responses) == 1
    with TestClient(client.app, base_url="https://testserver", client=("10.0.0.2", 50000)) as other:
        other_ip_response = other.post(
            "/api/auth/token", data={"username": "other", "password": "12345678"}
        )
        assert other_ip_response.status_code == 401


@pytest.mark.parametrize(
    ("name", "password"),
    [
        pytest.param(ANN_NAME, "87654321", id="incorrect password"),
        pytest.param("annn", ANN_PASSWORD, id="incorrect username"),
    ],
)
def test_auth_with_incorrect_form(client: TestClient, name: str, password: str) -> None:
    register_response = client.post("/api/users", json={"name": ANN_NAME, "password": ANN_PASSWORD})
    assert register_response.status_code == 201
    response = client.post("/api/auth/token", data={"username": name, "password": password})
    assert response.status_code == 401
    assert response.json()["detail"] == "Incorrect username or password"
    assert response.headers["WWW-Authenticate"] == "Bearer"


def test_refresh_token(client: TestClient, ann_refresh_token: str) -> None:
    refresh_response = client.post("/api/auth/refresh")
    assert refresh_response.status_code == 200
    assert refresh_response.cookies["refresh_token"] != ann_refresh_token
    new_headers = {"Authorization": f"Bearer {refresh_response.json()['access_token']}"}
    response = client.get("/api/users/me", headers=new_headers)
    assert response.status_code == 200


def test_refresh_token_with_race(client: TestClient, ann_refresh_token: str) -> None:
    async def scenario() -> list[tuple[str, int] | BaseException]:
        engine = create_async_engine(get_settings().database_url)
        session_maker = async_sessionmaker(engine, expire_on_commit=False)

        async def inside_coro() -> tuple[str, int]:
            async with session_maker() as session:
                repo = SqlAlchemyRepository(session)
                service = MainService(
                    repo, timedelta(days=get_settings().refresh_token_expire_days)
                )
                return await service.update_refresh_token(ann_refresh_token)

        try:
            return list(
                await asyncio.gather(*[inside_coro() for _ in range(2)], return_exceptions=True)
            )
        finally:
            await engine.dispose()

    results = asyncio.run(scenario())
    success_results = [result for result in results if isinstance(result, tuple)]
    error_results = [result for result in results if isinstance(result, AuthError)]

    assert len(success_results) == 1
    assert len(error_results) == 1

    new_refresh_token, _ = success_results[0]
    client.cookies.set(name="refresh_token", value=new_refresh_token)
    response = client.post("/api/auth/refresh")
    assert response.status_code == 401


def test_without_refresh_cookie(client: TestClient) -> None:
    response = client.post("/api/auth/refresh")
    assert response.status_code == 401


def test_old_refresh_token_revoked(client: TestClient, ann_refresh_token: str) -> None:
    refresh_response = client.post("/api/auth/refresh")
    assert refresh_response.status_code == 200
    client.cookies.clear()
    client.cookies.set(name="refresh_token", value=ann_refresh_token)
    response = client.post("/api/auth/refresh")
    assert response.status_code == 401


def test_revoke_all_tokens(client: TestClient, ann_refresh_token: str) -> None:
    refresh_response = client.post("/api/auth/refresh")
    assert refresh_response.status_code == 200
    client.cookies.clear()
    client.cookies.set(name="refresh_token", value=ann_refresh_token)
    response = client.post("/api/auth/refresh")
    assert response.status_code == 401
    new_refresh_token = refresh_response.cookies["refresh_token"]
    client.cookies.clear()
    client.cookies.set(name="refresh_token", value=new_refresh_token)
    response_with_new = client.post("/api/auth/refresh")
    assert response_with_new.status_code == 401


def test_logout(client: TestClient, ann_refresh_token: str) -> None:
    logout_response = client.post("/api/auth/logout")
    assert logout_response.status_code == 204
    assert "Max-Age=0" in logout_response.headers["Set-Cookie"]
    assert "Path=/api/auth" in logout_response.headers["Set-Cookie"]
    client.cookies.clear()
    client.cookies.set(name="refresh_token", value=ann_refresh_token)
    refresh_response = client.post("/api/auth/refresh")
    assert refresh_response.status_code == 401


def test_logout_with_same_token(client: TestClient, ann_refresh_token: str) -> None:
    logout_response1 = client.post("/api/auth/logout")
    assert logout_response1.status_code == 204
    client.cookies.clear()
    client.cookies.set(name="refresh_token", value=ann_refresh_token)
    logout_response2 = client.post("/api/auth/logout")
    assert logout_response2.status_code == 204


def test_logout_without_cookie(client: TestClient) -> None:
    logout_response = client.post("/api/auth/logout")
    assert logout_response.status_code == 204


def test_logout_with_trash_token(client: TestClient, ann_refresh_token: str) -> None:
    trash_refresh_token = generate_refresh_token()
    client.cookies.clear()
    client.cookies.set(name="refresh_token", value=trash_refresh_token)
    logout_response1 = client.post("/api/auth/logout")
    assert logout_response1.status_code == 204


def test_trash_refresh_token(client: TestClient, ann_refresh_token: str) -> None:
    trash_refresh_token = generate_refresh_token()
    client.cookies.clear()
    client.cookies.set(name="refresh_token", value=trash_refresh_token)
    response = client.post("/api/auth/refresh")
    assert response.status_code == 401


def test_expired_refresh_token(monkeypatch: pytest.MonkeyPatch, client: TestClient) -> None:
    register_response = client.post("/api/users", json={"name": ANN_NAME, "password": ANN_PASSWORD})
    assert register_response.status_code == 201
    monkeypatch.setenv("APP_REFRESH_TOKEN_EXPIRE_DAYS", "-1")
    get_settings.cache_clear()
    auth_response = client.post(
        "/api/auth/token", data={"username": ANN_NAME, "password": ANN_PASSWORD}
    )
    assert auth_response.status_code == 200
    expired_refresh_token = SimpleCookie(auth_response.headers["Set-Cookie"]).get("refresh_token")
    assert expired_refresh_token is not None
    client.cookies.clear()
    client.cookies.set(name="refresh_token", value=str(expired_refresh_token))
    refresh_response = client.post("/api/auth/refresh")
    assert refresh_response.status_code == 401
