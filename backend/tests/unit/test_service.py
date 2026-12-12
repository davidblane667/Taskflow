import asyncio

import pytest

from taskflow.errors import AuthError, ConflictError, NotFoundError
from taskflow.schemas import TaskIn, TaskPatch, UserIn
from taskflow.security import hash_password, hash_refresh_token, verify_password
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
        asyncio.run(service.create_task(user=user, data=TaskIn(title="DEPLOY")))


def test_create_task_with_same_title_in_other_user(
    service: MainService, repo: FakeRepository
) -> None:
    user_ann = asyncio.run(repo.add_user(name=ANN_NAME, hashed_password=ANN_PASSWORD))
    user_bob = asyncio.run(repo.add_user(name="bob", hashed_password="12345678"))
    asyncio.run(repo.add_task(user_id=user_ann.id, title="Deploy"))
    task = asyncio.run(service.create_task(user=user_bob, data=TaskIn(title="Deploy")))
    assert task.title == "Deploy"
    assert task.user_id == user_bob.id
    assert repo.tasks[task.id] is task


def test_update_task_with_same_title(service: MainService, repo: FakeRepository) -> None:
    user = asyncio.run(repo.add_user(name=ANN_NAME, hashed_password=ANN_PASSWORD))
    asyncio.run(repo.add_task(user_id=user.id, title="Deploy"))
    task = asyncio.run(repo.add_task(user_id=user.id, title="Fix bug"))
    with pytest.raises(ConflictError, match="task with title"):
        asyncio.run(service.update_task(task_id=task.id, user=user, data=TaskPatch(title="Deploy")))


def test_update_same_task_with_same_title(service: MainService, repo: FakeRepository) -> None:
    user = asyncio.run(repo.add_user(name=ANN_NAME, hashed_password=ANN_PASSWORD))
    task = asyncio.run(repo.add_task(user_id=user.id, title="Fix bug"))
    result = asyncio.run(
        service.update_task(task_id=task.id, user=user, data=TaskPatch(title="FIX BUG"))
    )
    assert result.title == "FIX BUG"


def test_get_undefined_task(service: MainService, repo: FakeRepository) -> None:
    user = asyncio.run(repo.add_user(name=ANN_NAME, hashed_password=ANN_PASSWORD))
    with pytest.raises(NotFoundError, match="not found"):
        asyncio.run(service.get_task(task_id=99, user=user))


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
    ],
)
def test_authenticate_with_incorrect_args(
    service: MainService, repo: FakeRepository, name: str, password: str
) -> None:
    hashed_password = hash_password(ANN_PASSWORD)
    asyncio.run(repo.add_user(name=ANN_NAME, hashed_password=hashed_password))
    with pytest.raises(AuthError, match="Incorrect username or password"):
        asyncio.run(service.authenticate(name, password))


def test_get_alien_task(service: MainService, repo: FakeRepository) -> None:
    user_ann = asyncio.run(repo.add_user(name=ANN_NAME, hashed_password=ANN_PASSWORD))
    user_bob = asyncio.run(repo.add_user(name="bob", hashed_password="12345678"))
    task_ann = asyncio.run(repo.add_task(user_id=user_ann.id, title="Fix bug"))
    with pytest.raises(NotFoundError, match="not found"):
        asyncio.run(service.get_task(task_id=task_ann.id, user=user_bob))


def test_update_alien_task(service: MainService, repo: FakeRepository) -> None:
    user_ann = asyncio.run(repo.add_user(name=ANN_NAME, hashed_password=ANN_PASSWORD))
    user_bob = asyncio.run(repo.add_user(name="bob", hashed_password="12345678"))
    task_ann = asyncio.run(repo.add_task(user_id=user_ann.id, title="Fix bug"))
    with pytest.raises(NotFoundError, match="not found"):
        asyncio.run(
            service.update_task(task_id=task_ann.id, user=user_bob, data=TaskPatch(title="Deploy"))
        )
    assert repo.tasks[task_ann.id].title == "Fix bug"


def test_delete_alien_task(service: MainService, repo: FakeRepository) -> None:
    user_ann = asyncio.run(repo.add_user(name=ANN_NAME, hashed_password=ANN_PASSWORD))
    user_bob = asyncio.run(repo.add_user(name="bob", hashed_password="12345678"))
    task_ann = asyncio.run(repo.add_task(user_id=user_ann.id, title="Fix bug"))
    with pytest.raises(NotFoundError, match="not found"):
        asyncio.run(service.delete_task(task_id=task_ann.id, user=user_bob))
    assert repo.tasks.get(task_ann.id) is not None


def test_issue_refresh_token(service: MainService, repo: FakeRepository) -> None:
    user_ann = asyncio.run(repo.add_user(name=ANN_NAME, hashed_password=ANN_PASSWORD))
    refresh_token = asyncio.run(service.issue_refresh_token(user_ann))
    repo_token = next((token for token in repo.tokens.values()), None)
    assert repo_token is not None
    assert repo_token.token_hash != refresh_token
    assert repo_token.token_hash == hash_refresh_token(refresh_token)


def test_rotation_revokes_old_token(service: MainService, repo: FakeRepository) -> None:
    user_ann = asyncio.run(repo.add_user(name=ANN_NAME, hashed_password=ANN_PASSWORD))
    refresh_token = asyncio.run(service.issue_refresh_token(user_ann))
    asyncio.run(service.update_refresh_token(refresh_token))
    tokens_gen = (token for token in repo.tokens.values())
    old_refresh_token = next(tokens_gen)
    new_refresh_token = next(tokens_gen)
    assert old_refresh_token is not None
    assert old_refresh_token.revoked
    assert new_refresh_token is not None
    assert new_refresh_token.revoked is not True


def test_revoke_all_refresh_token(service: MainService, repo: FakeRepository) -> None:
    user_ann = asyncio.run(repo.add_user(name=ANN_NAME, hashed_password=ANN_PASSWORD))
    refresh_token = asyncio.run(service.issue_refresh_token(user_ann))
    commit_count = repo.commit_count
    asyncio.run(service.update_refresh_token(refresh_token))
    with pytest.raises(AuthError, match="Refresh token is invalid"):
        asyncio.run(service.update_refresh_token(refresh_token))
    assert all(token.revoked for token in repo.tokens.values())
    assert repo.commit_count > commit_count
