import logging
import string

import pytest
from fastapi.testclient import TestClient

from tests.constants import ANN_NAME, ANN_PASSWORD


def test_add_request_id(client: TestClient) -> None:
    response = client.post("/api/users", json={"name": ANN_NAME, "password": ANN_PASSWORD})
    assert response.headers["X-Request-ID"]
    assert len(response.headers["X-Request-ID"]) == 32
    assert all(item in string.hexdigits for item in response.headers["X-Request-ID"])


def test_return_existing_correct_request_id(client: TestClient) -> None:
    existing_request_id = "abc-123"
    response = client.post(
        "/api/users",
        json={"name": ANN_NAME, "password": ANN_PASSWORD},
        headers={"X-Request-ID": existing_request_id},
    )
    assert response.headers["X-Request-ID"] == existing_request_id


@pytest.mark.parametrize(
    "existing_incorrect_request_id",
    [
        pytest.param("abc-123@#%$$!@#", id="with incorrect symbols"),
        pytest.param("a" * 65, id="too long"),
    ],
)
def test_return_new_request_id_if_get_incorrect(
    client: TestClient, existing_incorrect_request_id: str
) -> None:
    response = client.post(
        "/api/users",
        json={"name": ANN_NAME, "password": ANN_PASSWORD},
        headers={"X-Request-ID": existing_incorrect_request_id},
    )
    assert response.headers["X-Request-ID"]
    assert len(response.headers["X-Request-ID"]) == 32
    assert response.headers["X-Request-ID"] != existing_incorrect_request_id


def test_request_id_with_404_route(client: TestClient) -> None:
    response = client.post("/api/unknown")
    assert response.headers["X-Request-ID"]
    assert len(response.headers["X-Request-ID"]) == 32


def test_logs(client: TestClient, caplog: pytest.LogCaptureFixture) -> None:
    caplog.set_level(logging.INFO, logger="taskflow.access")
    response = client.post("/api/users", json={"name": ANN_NAME, "password": ANN_PASSWORD})
    records = caplog.records
    assert len(records) == 1
    messages = records[0].message.split(" ")
    logs_value = {}
    for message in messages:
        title, value = message.split("=")
        logs_value[title] = value
    assert logs_value.get("method") == "POST"
    assert logs_value.get("path") == "/api/users"
    assert logs_value.get("status") == "201"
    assert logs_value.get("request_id") == response.headers["X-Request-ID"]


def test_cors_headers(client: TestClient) -> None:
    origin = "http://localhost:3000"
    response = client.options(
        url="/api/tasks", headers={"Origin": origin, "Access-Control-Request-Method": "POST"}
    )
    assert response.status_code == 200
    assert response.headers["Access-Control-Allow-Origin"] == origin
    assert response.headers["Access-Control-Allow-Credentials"] == "true"


def test_cors_headers_from_wrong_origin(client: TestClient) -> None:
    origin = "https://evil.com"
    response = client.options(
        url="/api/tasks", headers={"Origin": origin, "Access-Control-Request-Method": "POST"}
    )
    assert response.status_code == 400
    assert "Access-Control-Allow-Origin" not in response.headers


def test_cors_expose_headers(client: TestClient) -> None:
    origin = "http://localhost:3000"
    response = client.options(
        url="/api/tasks", headers={"Origin": origin, "Access-Control-Request-Method": "POST"}
    )
    assert response.status_code == 200
    assert "X-Request-ID" in response.headers
