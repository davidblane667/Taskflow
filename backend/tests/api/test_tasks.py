import asyncio
from datetime import timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from taskflow.config import get_settings
from taskflow.errors import ConflictError
from taskflow.models import Task
from taskflow.repository import SqlAlchemyRepository
from taskflow.schemas import TaskIn, TaskPatch
from taskflow.service import MainService


def test_create_task(client: TestClient, ann_headers: dict[str, str], ann_id: int) -> None:
    response = client.post(
        "/api/tasks", json={"title": "Deploy", "priority": 5}, headers=ann_headers
    )
    assert response.status_code == 201
    assert response.json() == {
        "id": 1,
        "title": "Deploy",
        "priority": 5,
        "done": False,
        "user_id": ann_id,
        "description": None,
    }


def test_create_task_with_wrong_priority(client: TestClient, ann_headers: dict[str, str]) -> None:
    response = client.post(
        "/api/tasks", json={"title": "Deploy", "priority": 6}, headers=ann_headers
    )
    assert response.status_code == 422
    assert [e["loc"] for e in response.json()["detail"]] == [["body", "priority"]]


@pytest.mark.parametrize(
    "title",
    [
        "DEPLOY",
        "deploy",
    ],
)
def test_create_task_with_same_title(
    client: TestClient, ann_headers: dict[str, str], ann_task: int, title: str
) -> None:
    response = client.post("/api/tasks", json={"title": title}, headers=ann_headers)
    assert response.status_code == 409
    assert response.json() == {"detail": f"task with title '{title}' already exists"}


def test_create_task_with_race(client: TestClient, ann_id: int) -> None:
    async def scenario() -> list[Task | BaseException]:
        engine = create_async_engine(get_settings().database_url)
        session_maker = async_sessionmaker(engine, expire_on_commit=False)

        async def inside_coro() -> Task:
            async with session_maker() as session:
                repo = SqlAlchemyRepository(session)
                service = MainService(
                    repo, timedelta(days=get_settings().refresh_token_expire_days)
                )
                user = await service.get_user(ann_id)
                return await service.create_task(user=user, data=TaskIn(title="DEPLOY"))

        try:
            return list(
                await asyncio.gather(*[inside_coro() for _ in range(2)], return_exceptions=True)
            )
        finally:
            await engine.dispose()

    results = asyncio.run(scenario())
    success_results = [result for result in results if isinstance(result, Task)]
    error_results = [result for result in results if isinstance(result, ConflictError)]
    unexpected = [result for result in results if not isinstance(result, (Task, ConflictError))]

    assert not unexpected, unexpected
    assert len(success_results) == 1
    assert len(error_results) == 1


def test_filter_user_tasks_by_min_priority(
    client: TestClient, ann_headers: dict[str, str], ann_id: int, ann_task: int
) -> None:
    client.post("/api/tasks", json={"title": "Tech dept", "priority": 5}, headers=ann_headers)
    response = client.get("/api/tasks", params={"min_priority": 4}, headers=ann_headers)
    assert response.status_code == 200
    assert response.json() == [
        {
            "id": 2,
            "title": "Tech dept",
            "priority": 5,
            "done": False,
            "user_id": ann_id,
            "description": None,
        },
    ]


def test_get_task(
    client: TestClient, ann_headers: dict[str, str], ann_task: int, ann_id: int
) -> None:
    response = client.get(f"/api/tasks/{ann_task}", headers=ann_headers)
    assert response.status_code == 200
    assert response.json() == {
        "id": ann_task,
        "title": "Deploy",
        "priority": 3,
        "done": False,
        "user_id": ann_id,
        "description": None,
    }


def test_get_undefined_task(client: TestClient, ann_headers: dict[str, str]) -> None:
    task_id = 99
    response = client.get(f"/api/tasks/{task_id}", headers=ann_headers)
    assert response.status_code == 404
    assert response.json() == {"detail": f"task {task_id} not found"}


@pytest.mark.parametrize("limit", [0, 101])
def test_get_user_tasks_with_wrong_limit(
    client: TestClient, ann_headers: dict[str, str], limit: int
) -> None:
    response = client.get("/api/tasks", params={"limit": limit}, headers=ann_headers)
    assert response.status_code == 422
    assert [e["loc"] for e in response.json()["detail"]] == [["query", "limit"]]


def test_patch_task_with_same_name_in_other_user(
    client: TestClient,
    ann_headers: dict[str, str],
    bob_headers: dict[str, str],
    ann_task: int,
    ann_id: int,
) -> None:
    client.post("/api/tasks", json={"title": "Bug fix"}, headers=bob_headers)
    response = client.patch(
        f"/api/tasks/{ann_task}", json={"title": "Bug fix"}, headers=ann_headers
    )
    assert response.status_code == 200
    assert response.json() == {
        "id": ann_task,
        "title": "Bug fix",
        "priority": 3,
        "done": False,
        "user_id": ann_id,
        "description": None,
    }


def test_patch_task_with_same_name(
    client: TestClient, ann_headers: dict[str, str], ann_task: int
) -> None:
    client.post("/api/tasks", json={"title": "Bug fix"}, headers=ann_headers)
    response = client.patch(
        f"/api/tasks/{ann_task}", json={"title": "Bug fix"}, headers=ann_headers
    )
    assert response.status_code == 409
    assert response.json() == {"detail": "task with title 'Bug fix' already exists"}


def test_patch_same_task_with_same_name(
    client: TestClient, ann_headers: dict[str, str], ann_task: int, ann_id: int
) -> None:
    response = client.patch(f"/api/tasks/{ann_task}", json={"title": "DEPLOY"}, headers=ann_headers)
    assert response.status_code == 200
    assert response.json() == {
        "id": ann_task,
        "title": "DEPLOY",
        "priority": 3,
        "done": False,
        "user_id": ann_id,
        "description": None,
    }


def test_patch_task_with_race(client: TestClient, ann_id: int, ann_headers: dict[str, str]) -> None:
    response_task_1 = client.post("/api/tasks", json={"title": "Test 1"}, headers=ann_headers)
    assert response_task_1.status_code == 201
    task_id_1 = response_task_1.json()["id"]
    response_task_2 = client.post("/api/tasks", json={"title": "Test 2"}, headers=ann_headers)
    assert response_task_2.status_code == 201
    task_id_2 = response_task_2.json()["id"]

    async def scenario() -> list[Task | BaseException]:
        engine = create_async_engine(get_settings().database_url)
        session_maker = async_sessionmaker(engine, expire_on_commit=False)

        async def inside_coro(task_id: int) -> Task:
            async with session_maker() as session:
                repo = SqlAlchemyRepository(session)
                service = MainService(
                    repo, timedelta(days=get_settings().refresh_token_expire_days)
                )
                user = await service.get_user(ann_id)
                return await service.update_task(
                    task_id=task_id, user=user, data=TaskPatch(title="DEPLOY")
                )

        try:
            return list(
                await asyncio.gather(
                    *[inside_coro(t_id) for t_id in [task_id_1, task_id_2]], return_exceptions=True
                )
            )
        finally:
            await engine.dispose()

    results = asyncio.run(scenario())
    success_results = [result for result in results if isinstance(result, Task)]
    error_results = [result for result in results if isinstance(result, ConflictError)]
    unexpected = [result for result in results if not isinstance(result, (Task, ConflictError))]

    assert not unexpected, unexpected
    assert len(success_results) == 1
    assert len(error_results) == 1


@pytest.mark.parametrize("field", ["title", "priority", "done"])
def test_patch_task_with_null(
    client: TestClient, ann_headers: dict[str, str], ann_task: int, field: str
) -> None:
    response = client.patch(f"/api/tasks/{ann_task}", json={field: None}, headers=ann_headers)
    assert response.status_code == 422
    assert [e["loc"] for e in response.json()["detail"]] == [["body", field]]


def test_task_404_after_delete(
    client: TestClient, ann_headers: dict[str, str], ann_task: int
) -> None:
    response_delete = client.delete(f"/api/tasks/{ann_task}", headers=ann_headers)
    assert response_delete.status_code == 204
    response = client.get(f"/api/tasks/{ann_task}", headers=ann_headers)
    assert response.status_code == 404
