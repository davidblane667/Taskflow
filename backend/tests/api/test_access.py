import pytest
from fastapi.testclient import TestClient


@pytest.mark.parametrize(
    ("method", "path"),
    [
        ("POST", "/api/tasks"),
        ("GET", "/api/tasks"),
        ("GET", "/api/tasks/1"),
        ("PATCH", "/api/tasks/1"),
        ("DELETE", "/api/tasks/1"),
    ],
)
def test_work_with_tasks_without_token(client: TestClient, method: str, path: str) -> None:
    response = client.request(method, path)
    assert response.status_code == 401
    assert response.json() == {"detail": "Not authenticated"}


def test_work_with_alien_tasks_with_token(
    client: TestClient,
    ann_headers: dict[str, str],
    bob_headers: dict[str, str],
    ann_task: int,
    ann_id: int,
) -> None:
    response_get = client.get(f"/api/tasks/{ann_task}", headers=bob_headers)
    assert response_get.status_code == 404
    assert response_get.json()["detail"] == f"task {ann_task} not found"
    response_patch = client.patch(
        f"/api/tasks/{ann_task}", json={"title": "DEPLOY"}, headers=bob_headers
    )
    assert response_patch.status_code == 404
    assert response_get.json()["detail"] == f"task {ann_task} not found"
    response_delete = client.delete(f"/api/tasks/{ann_task}", headers=bob_headers)
    assert response_delete.status_code == 404
    assert response_get.json()["detail"] == f"task {ann_task} not found"
    response = client.get(f"/api/tasks/{ann_task}", headers=ann_headers)
    assert response.json() == {
        "id": ann_task,
        "title": "Deploy",
        "priority": 3,
        "done": False,
        "user_id": ann_id,
        "description": None,
    }


def test_get_tasks_has_no_other_tasks(
    client: TestClient,
    ann_headers: dict[str, str],
    bob_headers: dict[str, str],
    bob_id: int,
    ann_task: int,
) -> None:
    res_create = client.post("/api/tasks", json={"title": "Fix bug"}, headers=bob_headers)
    assert res_create.status_code == 201
    response = client.get("/api/tasks", headers=bob_headers)
    assert all(task["user_id"] == bob_id for task in response.json())


def test_create_task_not_affect_other_tasks(
    client: TestClient, ann_headers: dict[str, str], bob_headers: dict[str, str], bob_id: int
) -> None:
    res_create = client.post("/api/tasks", json={"title": "Fix bug"}, headers=bob_headers)
    assert res_create.status_code == 201
    response = client.get("/api/tasks", headers=ann_headers)
    assert response.json() == []


def test_create_task_with_same_title_for_other_user(
    client: TestClient, ann_headers: dict[str, str], bob_headers: dict[str, str]
) -> None:
    ann_create_response = client.post("/api/tasks", json={"title": "Deploy"}, headers=ann_headers)
    assert ann_create_response.status_code == 201
    bob_create_response = client.post("/api/tasks", json={"title": "Deploy"}, headers=bob_headers)
    assert bob_create_response.status_code == 201
