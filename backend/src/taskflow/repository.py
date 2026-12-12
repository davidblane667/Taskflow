from datetime import datetime
from typing import Protocol

from sqlalchemy import select, func, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from taskflow.errors import TitleTakenError
from taskflow.models import User, Task, RefreshToken, IX_TASKS_USER_ID_LOWER_TITLE
from taskflow.schemas import UserStats
from taskflow.utils import utc_now


class Repository(Protocol):
    async def add_token(
        self, user_id: int, hashed_token: str, expires_at: datetime
    ) -> RefreshToken: ...

    async def get_token(
        self, token_hash: str, is_for_update: bool = False
    ) -> RefreshToken | None: ...

    async def revoke_all_user_tokens(self, user_id: int) -> None: ...

    async def add_user(self, name: str, hashed_password: str) -> User: ...

    async def add_task(
        self, user_id: int, title: str, description: str | None = None, priority: int = 3
    ) -> Task: ...

    async def update_task(self, task: Task) -> Task: ...

    async def get_user(self, user_id: int) -> User | None: ...

    async def get_user_by_name(self, name: str) -> User | None: ...

    async def get_task(self, task_id: int, user_id: int) -> Task | None: ...

    async def get_user_tasks(self, user_id: int, min_priority: int, limit: int) -> list[Task]: ...

    async def get_users_stats(self) -> list[UserStats]: ...

    async def delete_task(self, task: Task) -> None: ...

    async def username_taken(self, name: str) -> bool: ...

    async def commit(self) -> None: ...


class SqlAlchemyRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def _try_flush_to_check_unique_violation(self) -> None:
        try:
            await self.session.flush()
        except IntegrityError as exc:
            cause = exc.orig.__cause__ if exc.orig is not None else None
            if getattr(cause, "constraint_name", None) == IX_TASKS_USER_ID_LOWER_TITLE:
                raise TitleTakenError from exc
            raise

    async def add_token(
        self, user_id: int, hashed_token: str, expires_at: datetime
    ) -> RefreshToken:
        token = RefreshToken(user_id=user_id, token_hash=hashed_token, expires_at=expires_at)
        self.session.add(token)
        await self.session.flush()
        return token

    async def get_token(self, token_hash: str, is_for_update: bool = False) -> RefreshToken | None:
        stmt = select(RefreshToken).where(
            RefreshToken.token_hash == token_hash, RefreshToken.expires_at > utc_now()
        )
        if is_for_update:
            stmt = stmt.with_for_update()
        return (await self.session.execute(stmt)).scalar_one_or_none()

    async def revoke_all_user_tokens(self, user_id: int) -> None:
        stmt = update(RefreshToken).where(RefreshToken.user_id == user_id).values(revoked=True)
        await self.session.execute(stmt)

    async def add_user(self, name: str, hashed_password: str) -> User:
        user = User(name=name, hashed_password=hashed_password)
        self.session.add(user)
        await self.session.flush()
        return user

    async def add_task(
        self, user_id: int, title: str, description: str | None = None, priority: int = 3
    ) -> Task:
        task = Task(title=title, priority=priority, description=description, user_id=user_id)
        self.session.add(task)
        await self._try_flush_to_check_unique_violation()
        return task

    async def update_task(self, task: Task) -> Task:
        await self._try_flush_to_check_unique_violation()
        return task

    async def get_user(self, user_id: int) -> User | None:
        return await self.session.get(User, user_id)

    async def get_user_by_name(self, name: str) -> User | None:
        return (await self.session.scalars(select(User).where(User.name == name))).first()

    async def get_task(self, task_id: int, user_id: int) -> Task | None:
        return (
            await self.session.scalars(
                select(Task).where(Task.id == task_id, Task.user_id == user_id)
            )
        ).first()

    async def get_user_tasks(self, user_id: int, min_priority: int, limit: int) -> list[Task]:
        stmt = (
            select(Task)
            .where(Task.user_id == user_id, Task.priority >= min_priority)
            .order_by(Task.id)
            .limit(limit)
        )
        tasks_row = (await self.session.scalars(stmt)).all()
        return list(tasks_row)

    async def get_users_stats(self) -> list[UserStats]:
        stmt = (
            select(User.name, func.count(Task.id), func.count(Task.id).filter(Task.done.is_(False)))
            .outerjoin(User.tasks)
            .group_by(User.id)
            .order_by(User.name)
        )
        results = (await self.session.execute(stmt)).all()
        return [UserStats(name=name, total=total, open=open_) for name, total, open_ in results]

    async def delete_task(self, task: Task) -> None:
        await self.session.delete(task)

    async def username_taken(self, name: str) -> bool:
        user_id_with_same_name = (
            await self.session.scalars(select(User.id).where(User.name == name))
        ).first()
        return user_id_with_same_name is not None

    async def commit(self) -> None:
        await self.session.commit()
