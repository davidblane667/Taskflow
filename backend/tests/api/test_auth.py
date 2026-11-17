import pytest
from fastapi.testclient import TestClient

from tests.constants import ANN_PASSWORD, ANN_NAME


def test_auth(client: TestClient) -> None:
    register_response = client.post("/users", json={"name": ANN_NAME, "password": ANN_PASSWORD})
    assert register_response.status_code == 201
    response = client.post("/auth/token", data={"username": ANN_NAME, "password": ANN_PASSWORD})
    assert response.status_code == 200
    assert response.json()["token_type"] == "bearer"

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
