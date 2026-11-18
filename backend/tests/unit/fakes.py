from taskflow.models import User, Task
from taskflow.schemas import UserStats

class FakeRepository:
    def __init__(self) -> None:
        self.users: dict[int, User] = {}
        self.tasks: dict[int, Task] = {}
        self._next_user_id: int = 0
        self._next_task_id: int = 0
        self.commit_count: int = 0

    async def add_user(self, name: str, hashed_password: str) -> User:
        user = User(name=name, hashed_password=hashed_password)
        self._next_user_id += 1
        user.id = self._next_user_id
        self.users[self._next_user_id] = user
        return user

    async def add_task(self, user_id: int, title: str, description: str | None = None, priority: int = 3) -> Task:
        task = Task(title=title, priority=priority, description=description, user_id=user_id)
        self._next_task_id += 1
        task.id = self._next_task_id
        self.tasks[self._next_task_id] = task
        return task

    async def get_user(self, user_id: int) -> User | None:
        return self.users.get(user_id)

    async def get_user_by_name(self, name: str) -> User | None:
        return next((user for user in self.users.values() if user.name == name), None)

    async def get_task(self, task_id: int, user_id: int) -> Task | None:
        return next((task for task in self.tasks.values() if task.id == task_id and task.user_id == user_id), None)

    async def get_user_tasks(self, user_id: int, min_priority: int, limit: int) -> list[Task]:
        tasks = [task for task in self.tasks.values() if task.priority >= min_priority and task.user_id == user_id]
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

    async def title_taken(self, user_id: int, title: str, exclude_id: int | None = None) -> bool:
        return any(
            task.title.lower() == title.lower()
            for task in self.tasks.values()
            if task.user_id == user_id and task.id != exclude_id
        )

    async def username_taken(self, name: str) -> bool:
        return any(
            user.name == name
            for user in self.users.values()
        )

    async def commit(self) -> None:
        self.commit_count += 1