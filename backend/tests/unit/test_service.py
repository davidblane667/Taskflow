import asyncio

import pytest

from taskflow.errors import ConflictError, NotFoundError, AuthError
from taskflow.schemas import UserIn, TaskIn, TaskPatch
from taskflow.security import password_hash, verify_password, hash_password
from taskflow.service import MainService
from tests.constants import ANN_NAME, ANN_PASSWORD
from tests.unit.fakes import FakeRepository


def test_create_user_with_same_name(service: MainService, repo: FakeRepository) -> None:
    asyncio.run(repo.add_user(name=ANN_NAME, hashed_password=ANN_PASSWORD))
    with pytest.raises(ConflictError, match="already exists"):
        asyncio.run(service.create_user(UserIn(name=ANN_NAME, password=ANN_PASSWORD)))

def test_create_task_with_same_title(service: MainService, repo: FakeRepository) -> None:
    user = asyncio.run(repo.add_user(name=ANN_NAME, hashed_password=ANN_PASSWORD))
    asyncio.run(repo.add_task(user_id=user.id, title="Deploy"))
    with pytest.raises(ConflictError, match="task with title"):
        asyncio.run(service.create_task(user_id=user.id, data=TaskIn(title="DEPLOY")))

def test_create_task_for_undefined_user(service: MainService) -> None:
    with pytest.raises(NotFoundError, match="not found"):
        asyncio.run(service.create_task(user_id=99, data=TaskIn(title="DEPLOY")))

def test_create_task_with_same_title_in_other_user(service: MainService, repo: FakeRepository) -> None:
    user_ann = asyncio.run(repo.add_user(name=ANN_NAME, hashed_password=ANN_PASSWORD))
    user_bob = asyncio.run(repo.add_user(name="bob", hashed_password=ANN_PASSWORD))
    asyncio.run(repo.add_task(user_id=user_ann.id, title="Deploy"))
    task = asyncio.run(service.create_task(user_id=user_bob.id, data=TaskIn(title="Deploy")))
    assert task.title == "Deploy"
    assert task.user_id == user_bob.id
    assert repo.tasks[task.id] is task

def test_update_task_with_same_title(service: MainService, repo: FakeRepository) -> None:
    user = asyncio.run(repo.add_user(name=ANN_NAME, hashed_password=ANN_PASSWORD))
    asyncio.run(repo.add_task(user_id=user.id, title="Deploy"))
    task = asyncio.run(repo.add_task(user_id=user.id, title="Fix bug"))
    with pytest.raises(ConflictError, match="task with title"):
        asyncio.run(service.update_task(task_id=task.id, data=TaskPatch(title="Deploy")))

def test_update_same_task_with_same_title(service: MainService, repo: FakeRepository) -> None:
    user = asyncio.run(repo.add_user(name=ANN_NAME, hashed_password=ANN_PASSWORD))
    task = asyncio.run(repo.add_task(user_id=user.id, title="Fix bug"))
    result = asyncio.run(service.update_task(task_id=task.id, data=TaskPatch(title="FIX BUG")))
    assert result.title == "FIX BUG"

def test_get_undefined_task(service: MainService) -> None:
    with pytest.raises(NotFoundError, match="not found"):
        asyncio.run(service.get_task(task_id=99))

def test_get_list_tasks_for_undefined_user(service: MainService, repo: FakeRepository) -> None:
    user = asyncio.run(repo.add_user(name=ANN_NAME, hashed_password=ANN_PASSWORD))
    asyncio.run(repo.add_task(user_id=user.id, title="Deploy"))
    with pytest.raises(NotFoundError, match="not found"):
        asyncio.run(service.list_tasks(user_id=99))

def test_commit_count_on_conflict(service: MainService, repo: FakeRepository) -> None:
    asyncio.run(repo.add_user(name=ANN_NAME, hashed_password=ANN_PASSWORD))
    with pytest.raises(ConflictError, match="already exists"):
        asyncio.run(service.create_user(UserIn(name=ANN_NAME, password=ANN_PASSWORD)))
    assert repo.commit_count == 0

def test_commit_count_with_success(service: MainService, repo: FakeRepository) -> None:
    asyncio.run(service.create_user(UserIn(name=ANN_NAME, password=ANN_PASSWORD)))
    assert repo.commit_count == 1
    
def test_create_user_save_hash_no_password(service: MainService, repo: FakeRepository) -> None:
    password = "password"
    user = asyncio.run(service.create_user(UserIn(name=ANN_NAME, password=password)))
    hashed_password = repo.users[user.id].hashed_password
    assert hashed_password != password
    assert verify_password(password, hashed_password)
    
@pytest.mark.parametrize(
    ("name", "password"),
    [
        pytest.param(ANN_NAME, "87654321", id="with incorrect password"),
        pytest.param("annn", ANN_PASSWORD, id="with incorrect name"),
    ]
)
def test_authenticate_with_incorrect_args(service: MainService, repo: FakeRepository, name: str, password: str) -> None:
    hashed_password = hash_password(ANN_PASSWORD)
    asyncio.run(repo.add_user(name=ANN_NAME, hashed_password=hashed_password))
    with pytest.raises(AuthError, match="Incorrect username or password"):
        asyncio.run(service.authenticate(name, password))