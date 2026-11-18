import pytest
from fastapi.testclient import TestClient

def test_create_task(client: TestClient, ann_headers: dict[str, str], ann_id: int) -> None:
    response = client.post("/tasks", json={"title": "Deploy", "priority": 5}, headers=ann_headers)
    assert response.status_code == 201
    assert response.json() == {"id": 1, "title": "Deploy", "priority": 5, "done": False, "user_id": ann_id}

def test_create_task_with_wrong_priority(client: TestClient, ann_headers: dict[str, str]) -> None:
    response = client.post("/tasks", json={"title": "Deploy", "priority": 6}, headers=ann_headers)
    assert response.status_code == 422
    assert [e["loc"] for e in response.json()["detail"]] == [['body', 'priority']]

@pytest.mark.parametrize(
    "title",
    [
        "DEPLOY",
        "deploy",
    ]
)
def test_create_task_with_same_title(client: TestClient, ann_headers: dict[str, str], ann_task: int, title: str) -> None:
    response = client.post("/tasks", json={"title": title}, headers=ann_headers)
    assert response.status_code == 409
    assert response.json() == {"detail": f"task with title '{title}' already exists"}

def test_filter_user_tasks_by_min_priority(client: TestClient, ann_headers: dict[str, str], ann_id: int, ann_task: int) -> None:
    client.post("/tasks", json={"title": "Tech dept", "priority": 5}, headers=ann_headers)
    response = client.get("/tasks", params={"min_priority": 4}, headers=ann_headers)
    assert response.status_code == 200
    assert response.json() == [
        {"id": 2, "title": "Tech dept", "priority": 5, "done": False, "user_id": ann_id},
    ]

def test_get_task(client: TestClient, ann_headers: dict[str, str], ann_task: int, ann_id: int) -> None:
    response = client.get(f"/tasks/{ann_task}", headers=ann_headers)
    assert response.status_code == 200
    assert response.json() == {"id": ann_task, "title": "Deploy", "priority": 3, "done": False, "user_id": ann_id}

def test_get_undefined_task(client: TestClient, ann_headers: dict[str, str]) -> None:
    task_id = 99
    response = client.get(f"/tasks/{task_id}", headers=ann_headers)
    assert response.status_code == 404
    assert response.json() == {"detail": f"task {task_id} not found"}

@pytest.mark.parametrize(
    "limit",
    [
        0,
        101
    ]
)
def test_get_user_tasks_with_wrong_limit(client: TestClient, ann_headers: dict[str, str], limit: int) -> None:
    response = client.get("/tasks", params={"limit": limit}, headers=ann_headers)
    assert response.status_code == 422
    assert [e["loc"] for e in response.json()["detail"]] == [['query', 'limit']]

def test_patch_task_with_same_name_in_other_user(client: TestClient, ann_headers: dict[str, str], bob_headers: dict[str, str], ann_task: int, ann_id: int) -> None:
    client.post("/tasks", json={"title": "Bug fix"}, headers=bob_headers)
    response = client.patch(f"/tasks/{ann_task}", json={"title": "Bug fix"}, headers=ann_headers)
    assert response.status_code == 200
    assert response.json() == {"id": ann_task, "title": "Bug fix", "priority": 3, "done": False, "user_id": ann_id}

def test_patch_task_with_same_name(client: TestClient, ann_headers: dict[str, str], ann_task: int) -> None:
    client.post("/tasks", json={"title": "Bug fix"}, headers=ann_headers)
    response = client.patch(f"/tasks/{ann_task}", json={"title": "Bug fix"}, headers=ann_headers)
    assert response.status_code == 409
    assert response.json() == {"detail": "task with title 'Bug fix' already exists"}

def test_patch_same_task_with_same_name(client: TestClient, ann_headers: dict[str, str], ann_task: int, ann_id: int) -> None:
    response = client.patch(f"/tasks/{ann_task}", json={"title": "DEPLOY"}, headers=ann_headers)
    assert response.status_code == 200
    assert response.json() == {"id": ann_task, "title": "DEPLOY", "priority": 3, "done": False, "user_id": ann_id}

@pytest.mark.parametrize(
    "field",
    [
        "title", "priority", "done"
    ]
)
def test_patch_task_with_null(client: TestClient, ann_headers: dict[str, str], ann_task: int, field: str) -> None:
    response = client.patch(f"/tasks/{ann_task}", json={field: None}, headers=ann_headers)
    assert response.status_code == 422
    assert [e["loc"] for e in response.json()["detail"]] == [["body", field]]

def test_task_404_after_delete(client: TestClient, ann_headers: dict[str, str], ann_task: int) -> None:
    response_delete = client.delete(f"/tasks/{ann_task}", headers=ann_headers)
    assert response_delete.status_code == 204
    response = client.get(f"/tasks/{ann_task}", headers=ann_headers)
    assert response.status_code == 404