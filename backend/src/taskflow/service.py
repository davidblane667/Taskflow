from datetime import timedelta, datetime

from taskflow.errors import ConflictError, NotFoundError, AuthError
from taskflow.models import User, Task
from taskflow.repository import Repository
from taskflow.schemas import UserIn, TaskIn, TaskPatch, UserStats
from taskflow.security import hash_password, verify_password, DUMMY_HASH, generate_refresh_token, hash_refresh_token
from taskflow.utils import utc_now


class MainService:
    def __init__(self, repo: Repository, refresh_ttl: timedelta):
        self.repo = repo
        self.refresh_ttl = refresh_ttl

    def _new_expiry(self) -> datetime:
        return utc_now() + self.refresh_ttl

    async def issue_refresh_token(self, user: User) -> str:
        token = generate_refresh_token()
        await self.repo.add_token(user.id, hash_refresh_token(token), self._new_expiry())
        await self.repo.commit()
        return token

    async def update_refresh_token(self, old_refresh_token: str) -> tuple[str, int]:
        hashed_token = hash_refresh_token(old_refresh_token)
        existing_token = await self.repo.get_token(token_hash=hashed_token, is_for_update=True)
        if existing_token is None:
            raise AuthError("Refresh token is invalid")
        user_id = existing_token.user_id
        if existing_token.revoked:
            await self.repo.revoke_all_user_tokens(user_id)
            await self.repo.commit()
            raise AuthError("Refresh token is invalid")
        new_token = generate_refresh_token()
        await self.repo.add_token(user_id, hash_refresh_token(new_token), self._new_expiry())
        existing_token.revoked = True
        await self.repo.commit()
        return new_token, user_id

    async def revoke_refresh_token(self, old_refresh_token: str) -> None:
        hashed_token = hash_refresh_token(old_refresh_token)
        existing_token = await self.repo.get_token(hashed_token)
        if existing_token is None:
            return
        existing_token.revoked = True
        await self.repo.commit()

    async def authenticate(self, name: str, password: str) -> User:
        user = await self.repo.get_user_by_name(name)
        if user is None:
            verify_password(password, DUMMY_HASH)
            raise AuthError("Incorrect username or password")
        is_password_verified = verify_password(password, user.hashed_password)
        if not is_password_verified:
            raise AuthError("Incorrect username or password")
        return user

    async def create_user(self, data: UserIn) -> User:
        is_user_name_taken = await self.repo.username_taken(data.name)
        if is_user_name_taken:
            raise ConflictError(f"user '{data.name}' already exists")
        hashed_password = hash_password(data.password)
        user = await self.repo.add_user(data.name, hashed_password)
        await self.repo.commit()
        return user

    async def create_task(self, user: User, data: TaskIn) -> Task:
        is_title_taken = await self.repo.title_taken(user.id, data.title)
        if is_title_taken:
            raise ConflictError(f"task with title '{data.title}' already exists")
        task = await self.repo.add_task(user.id, data.title, data.description, data.priority)
        await self.repo.commit()
        return task

    async def get_user(self, user_id: int) -> User:
        user = await self.repo.get_user(user_id)
        if user is None:
            raise NotFoundError(f"user {user_id} not found")
        return user

    async def list_tasks(self, user: User, min_priority: int = 1, limit: int = 10) -> list[Task]:
        tasks = await self.repo.get_user_tasks(user.id, min_priority, limit)
        return tasks

    async def get_task(self, task_id: int, user: User) -> Task:
        task = await self.repo.get_task(task_id, user.id)
        if task is None:
            raise NotFoundError(f"task {task_id} not found")
        return task

    async def update_task(self, task_id: int, user: User, data: TaskPatch) -> Task:
        task = await self.get_task(task_id, user)
        changes = data.model_dump(exclude_unset=True)
        if "title" in changes:
            title = changes["title"]
            is_title_taken = await self.repo.title_taken(task.user_id, title, task.id)
            if is_title_taken:
                raise ConflictError(f"task with title '{title}' already exists")
        for key, value in changes.items():
            setattr(task, key, value)
        await self.repo.commit()
        return task

    async def delete_task(self, task_id: int, user: User) -> None:
        task = await self.get_task(task_id, user)
        await self.repo.delete_task(task)
        await self.repo.commit()

    async def user_stats(self) -> list[UserStats]:
        return await self.repo.get_users_stats()