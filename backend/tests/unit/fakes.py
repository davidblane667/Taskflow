from datetime import datetime

from taskflow.errors import TitleTakenError
from taskflow.models import RefreshToken, Task, User
from taskflow.schemas import UserStats
from taskflow.utils import utc_now


class FakeRepository:
    def __init__(self) -> None:
        self.users: dict[int, User] = {}
        self.tasks: dict[int, Task] = {}
        self.tokens: dict[int, RefreshToken] = {}
        self._next_user_id: int = 0
        self._next_task_id: int = 0
        self._next_token_id: int = 0
        self.commit_count: int = 0

    def _check_title_taken(self, task: Task) -> None:
        tasks = [t for t in self.tasks.values() if t.user_id == task.user_id]
        if any(t.title.lower() == task.title.lower() for t in tasks if t.id != task.id):
            raise TitleTakenError()

    async def add_token(
        self, user_id: int, hashed_token: str, expires_at: datetime
    ) -> RefreshToken:
        token = RefreshToken(user_id=user_id, token_hash=hashed_token, expires_at=expires_at)
        self._next_token_id += 1
        token.id = self._next_token_id
        self.tokens[self._next_token_id] = token
        return token

    async def get_token(self, token_hash: str, is_for_update: bool = False) -> RefreshToken | None:
        return next(
            (
                token
                for token in self.tokens.values()
                if token.token_hash == token_hash and token.expires_at > utc_now()
            ),
            None,
        )

    async def revoke_all_user_tokens(self, user_id: int) -> None:
        for token in self.tokens.values():
            if token.user_id == user_id:
                token.revoked = True

    async def add_user(self, name: str, hashed_password: str) -> User:
        user = User(name=name, hashed_password=hashed_password)
        self._next_user_id += 1
        user.id = self._next_user_id
        self.users[self._next_user_id] = user
        return user

    async def add_task(
        self, user_id: int, title: str, description: str | None = None, priority: int = 3
    ) -> Task:
        task = Task(title=title, priority=priority, description=description, user_id=user_id)
        self._check_title_taken(task)
        self._next_task_id += 1
        task.id = self._next_task_id
        self.tasks[self._next_task_id] = task
        return task

    async def update_task(self, task: Task) -> Task:
        self._check_title_taken(task)
        return task

    async def get_user(self, user_id: int) -> User | None:
        return self.users.get(user_id)

    async def get_user_by_name(self, name: str) -> User | None:
        return next((user for user in self.users.values() if user.name == name), None)

    async def get_task(self, task_id: int, user_id: int) -> Task | None:
        return next(
            (
                task
                for task in self.tasks.values()
                if task.id == task_id and task.user_id == user_id
            ),
            None,
        )

    async def get_user_tasks(self, user_id: int, min_priority: int, limit: int) -> list[Task]:
        tasks = [
            task
            for task in self.tasks.values()
            if task.priority >= min_priority and task.user_id == user_id
        ]
        return tasks[:limit]

    async def get_users_stats(self) -> list[UserStats]:
        results: list[UserStats] = []
        for user in self.users.values():
            user_tasks = [task for task in self.tasks.values() if task.user_id == user.id]
            total = len(user_tasks)
            open_ = len([task for task in user_tasks if task.done == False])
            results.append(UserStats(name=user.name, total=total, open=open_))
        results.sort(key=lambda x: x.name)

        return results

    async def delete_task(self, task: Task) -> None:
        self.tasks.pop(task.id)

    async def username_taken(self, name: str) -> bool:
        return any(user.name == name for user in self.users.values())

    async def commit(self) -> None:
        self.commit_count += 1
