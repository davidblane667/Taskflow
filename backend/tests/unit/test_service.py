import asyncio

import pytest

from taskflow.errors import ConflictError, NotFoundError
from taskflow.schemas import UserIn, TaskIn, TaskPatch
from taskflow.service import MainService
from tests.unit.fakes import FakeRepository


def test_create_user_with_same_name(service: MainService, repo: FakeRepository) -> None:
    asyncio.run(repo.add_user(name="ann"))
    with pytest.raises(ConflictError, match="already exists"):
        asyncio.run(service.create_user(UserIn(name="ann")))

def test_create_task_with_same_title(service: MainService, repo: FakeRepository) -> None:
    user = asyncio.run(repo.add_user(name="ann"))
    asyncio.run(repo.add_task(user_id=user.id, title="Deploy"))
    with pytest.raises(ConflictError, match="task with title"):
        asyncio.run(service.create_task(user_id=user.id, data=TaskIn(title="DEPLOY")))

def test_create_task_for_undefined_user(service: MainService) -> None:
    with pytest.raises(NotFoundError, match="not found"):
        asyncio.run(service.create_task(user_id=99, data=TaskIn(title="DEPLOY")))

def test_create_task_with_same_title_in_other_user(service: MainService, repo: FakeRepository) -> None:
    user_ann = asyncio.run(repo.add_user(name="ann"))
    user_bob = asyncio.run(repo.add_user(name="bob"))
    asyncio.run(repo.add_task(user_id=user_ann.id, title="Deploy"))
    task = asyncio.run(service.create_task(user_id=user_bob.id, data=TaskIn(title="Deploy")))
    assert task.title == "Deploy"
    assert task.user_id == user_bob.id
    assert repo.tasks[task.id] is task

def test_update_task_with_same_title(service: MainService, repo: FakeRepository) -> None:
    user = asyncio.run(repo.add_user(name="ann"))
    asyncio.run(repo.add_task(user_id=user.id, title="Deploy"))
    task = asyncio.run(repo.add_task(user_id=user.id, title="Fix bug"))
    with pytest.raises(ConflictError, match="task with title"):
        asyncio.run(service.update_task(task_id=task.id, data=TaskPatch(title="Deploy")))

def test_update_same_task_with_same_title(service: MainService, repo: FakeRepository) -> None:
    user = asyncio.run(repo.add_user(name="ann"))
    task = asyncio.run(repo.add_task(user_id=user.id, title="Fix bug"))
    result = asyncio.run(service.update_task(task_id=task.id, data=TaskPatch(title="FIX BUG")))
    assert result.title == "FIX BUG"

def test_get_undefined_task(service: MainService) -> None:
    with pytest.raises(NotFoundError, match="not found"):
        asyncio.run(service.get_task(task_id=99))

def test_get_list_tasks_for_undefined_user(service: MainService, repo: FakeRepository) -> None:
    user = asyncio.run(repo.add_user(name="ann"))
    asyncio.run(repo.add_task(user_id=user.id, title="Deploy"))
    with pytest.raises(NotFoundError, match="not found"):
        asyncio.run(service.list_tasks(user_id=99))

def test_commit_count_on_conflict(service: MainService, repo: FakeRepository) -> None:
    asyncio.run(repo.add_user(name="ann"))
    with pytest.raises(ConflictError, match="already exists"):
        asyncio.run(service.create_user(UserIn(name="ann")))
    assert repo.commit_count == 0

def test_commit_count_with_success(service: MainService, repo: FakeRepository) -> None:
    asyncio.run(service.create_user(UserIn(name="ann")))
    assert repo.commit_count == 1
