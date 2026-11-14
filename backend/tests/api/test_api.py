import pytest
from fastapi.testclient import TestClient


def test_create_user(client: TestClient) -> None:
    response = client.post("/users", json={"name": "ann"})
    assert response.status_code == 201
    assert response.json() == {"id": 1, "name": "ann"}

def test_create_user_with_same_name(client: TestClient) -> None:
    client.post("/users", json={"name": "ann"})
    response = client.post("/users", json={"name": "ann"})
    assert response.status_code == 409
    assert response.json() == {"detail": "user 'ann' already exists"}

def test_create_task(client: TestClient, ann_id: int) -> None:
    response = client.post(f"/users/{ann_id}/tasks", json={"title": "Deploy", "priority": 5})
    assert response.status_code == 201
    assert response.json() == {"id": 1, "title": "Deploy", "priority": 5, "done": False, "user_id": ann_id}

def test_create_task_with_wrong_priority(client: TestClient, ann_id: int) -> None:
    response = client.post(f"/users/{ann_id}/tasks", json={"title": "Deploy", "priority": 6})
    assert response.status_code == 422
    assert [e["loc"] for e in response.json()["detail"]] == [['body', 'priority']]

@pytest.mark.parametrize(
    "title",
    [
        "DEPLOY",
        "deploy",
    ]
)
def test_create_task_with_same_title(client: TestClient, ann_id: int, title: str) -> None:
    client.post(f"/users/{ann_id}/tasks", json={"title": "Deploy"})
    response = client.post(f"/users/{ann_id}/tasks", json={"title": title})
    assert response.status_code == 409
    assert response.json() == {"detail": f"task with title '{title}' already exists"}

def test_create_task_with_same_title_in_other_user(client: TestClient, ann_id: int) -> None:
    bob_id = client.post("/users", json={"name": "bob"}).json()["id"]
    client.post(f"/users/{ann_id}/tasks", json={"title": "Deploy"})

    response = client.post(f"/users/{bob_id}/tasks", json={"title": "Deploy"})
    assert response.status_code == 201
    assert response.json() == {"id": 2, "title": "Deploy", "priority": 3, "done": False, "user_id": bob_id}

def test_create_task_for_undefined_user(client: TestClient) -> None:
    undefined_user_id = 99
    response = client.post(f"/users/{undefined_user_id}/tasks", json={"title": "Deploy"})
    assert response.status_code == 404
    assert response.json() == {"detail": f"user {undefined_user_id} not found"}

def test_get_user_tasks(client: TestClient, ann_id: int) -> None:
    client.post(f"/users/{ann_id}/tasks", json={"title": "Deploy", "priority": 5})
    client.post(f"/users/{ann_id}/tasks", json={"title": "Bug fix", "priority": 2})
    client.post(f"/users/{ann_id}/tasks", json={"title": "Tech dept", "priority": 5})
    response = client.get(f"/users/{ann_id}/tasks", params={"min_priority": 4})
    assert response.status_code == 200
    assert response.json() == [
        {"id": 1, "title": "Deploy", "priority": 5, "done": False, "user_id": ann_id},
        {"id": 3, "title": "Tech dept", "priority": 5, "done": False, "user_id": ann_id},
    ]

def test_get_task(client: TestClient, ann_id: int) -> None:
    task_id = client.post(f"/users/{ann_id}/tasks", json={"title": "Deploy", "priority": 5}).json()["id"]
    response = client.get(f"/tasks/{task_id}")
    assert response.status_code == 200
    assert response.json() == {"id": task_id, "title": "Deploy", "priority": 5, "done": False, "user_id": ann_id}

def test_get__undefined_task(client: TestClient, ann_id: int) -> None:
    task_id = 99
    client.post(f"/users/{ann_id}/tasks", json={"title": "Deploy", "priority": 5})
    response = client.get(f"/tasks/{task_id}")
    assert response.status_code == 404
    assert response.json() == {"detail": f"task {task_id} not found"}

@pytest.mark.parametrize(
    "limit",
    [
        0,
        101
    ]
)
def test_get_user_tasks_with_wrong_limit(client: TestClient, ann_id: int, limit: int) -> None:
    client.post(f"/users/{ann_id}/tasks", json={"title": "Deploy", "priority": 5})
    response = client.get(f"/users/{ann_id}/tasks", params={"limit": limit})
    assert response.status_code == 422
    assert [e["loc"] for e in response.json()["detail"]] == [['query', 'limit']]

def test_patch_task_with_same_name_in_other_user(client: TestClient, ann_id: int) -> None:
    bob_id = client.post("/users", json={"name": "bob"}).json()["id"]
    client.post(f"/users/{bob_id}/tasks", json={"title": "Bug fix"})
    task_id = client.post(f"/users/{ann_id}/tasks", json={"title": "Deploy"}).json()["id"]
    response = client.patch(f"/tasks/{task_id}", json={"title": "Bug fix"})
    assert response.status_code == 200
    assert response.json() == {"id": task_id, "title": "Bug fix", "priority": 3, "done": False, "user_id": ann_id}

def test_patch_task_with_same_name(client: TestClient, ann_id: int) -> None:
    client.post(f"/users/{ann_id}/tasks", json={"title": "Bug fix"})
    task_id = client.post(f"/users/{ann_id}/tasks", json={"title": "Deploy"}).json()["id"]
    response = client.patch(f"/tasks/{task_id}", json={"title": "Bug fix"})
    assert response.status_code == 409
    assert response.json() == {"detail": "task with title 'Bug fix' already exists"}

def test_patch_same_task_with_same_name(client: TestClient, ann_id: int) -> None:
    task_id = client.post(f"/users/{ann_id}/tasks", json={"title": "Deploy"}).json()["id"]
    response = client.patch(f"/tasks/{task_id}", json={"title": "DEPLOY"})
    assert response.status_code == 200
    assert response.json() == {"id": task_id, "title": "DEPLOY", "priority": 3, "done": False, "user_id": ann_id}

@pytest.mark.parametrize(
    "field",
    [
        "title", "priority", "done"
    ]
)
def test_patch_task_with_null(client: TestClient, ann_id: int, field: str) -> None:
    task_id = client.post(f"/users/{ann_id}/tasks", json={"title": "Deploy", "priority": 3}).json()["id"]
    response = client.patch(f"/tasks/{task_id}", json={field: None})
    assert response.status_code == 422
    assert [e["loc"] for e in response.json()["detail"]] == [["body", field]]

def test_user_stats_with_no_task(client: TestClient, ann_id: int) -> None:
    task_id = client.post(f"/users/{ann_id}/tasks", json={"title": "Deploy"}).json()["id"]
    client.post(f"/users/{ann_id}/tasks", json={"title": "Fix bug"})
    client.patch(f"/tasks/{task_id}", json={"done": True})
    client.post("/users", json={"name": "bob"})
    response = client.get("/users/stats")
    assert response.status_code == 200
    assert response.json() == [{"name": "ann", "total": 2, "open": 1}, {"name": "bob", "total": 0, "open": 0}]

def test_task_404_after_delete(client: TestClient, ann_id: int) -> None:
    task_id = client.post(f"/users/{ann_id}/tasks", json={"title": "Deploy"}).json()["id"]
    response_delete = client.delete(f"/tasks/{task_id}")
    assert response_delete.status_code == 204
    response = client.get(f"/tasks/{task_id}")
    assert response.status_code == 404

def test_isolate_bd(client: TestClient) -> None:
    response = client.get("/users/stats")
    assert response.status_code == 200
    assert response.json() == []