from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from functools import lru_cache
from typing import Annotated

from fastapi import Depends, FastAPI, HTTPException, Query, Request
from pydantic import BaseModel, Field, field_validator, ConfigDict
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from taskflow.models import Base, Task, User

class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="APP_", extra="ignore")
    database_url: str = "sqlite+aiosqlite:///tasks.db"

@lru_cache
def get_settings() -> Settings:
    return Settings()

@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    engine = create_async_engine(get_settings().database_url)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    app.state.sessionmaker = async_sessionmaker(engine, expire_on_commit=False)
    try:
        yield
    finally:
        await engine.dispose()

app = FastAPI(lifespan=lifespan)

async def get_session(request: Request) -> AsyncIterator[AsyncSession]:
    maker: async_sessionmaker[AsyncSession] = request.app.state.sessionmaker
    async with maker() as session:
        yield session

SessionDep = Annotated[AsyncSession, Depends(get_session)]

class TaskIn(BaseModel):
    title: str = Field(min_length=3)
    priority: int = Field(default=3, ge=1, le=5)
    description: str | None = Field(default=None)

class TaskPatch(BaseModel):
    title: str | None = Field(default=None, min_length=3)
    priority: int | None = Field(default=None, ge=1, le=5)
    done: bool | None = Field(default=None)

    @field_validator("title", "priority", "done")
    @classmethod
    def validate_null(cls, v: int | str | bool | None) -> int | str | bool:
        if v is None:
            raise ValueError("value cannot be null")
        return v

class TaskOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    title: str
    priority: int
    done: bool
    user_id: int

class UserIn(BaseModel):
    name: str = Field(min_length=2)

class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    name: str = Field(min_length=2)

class UserStats(BaseModel):
    name: str
    total: int
    open: int


async def get_task_or_404(task_id: int, session: SessionDep) -> Task:
    task = (await session.get(Task, task_id))
    if task is None:
        raise HTTPException(status_code=404, detail=f"task {task_id} not found")
    return task

TaskDep = Annotated[Task, Depends(get_task_or_404)]

async def get_user_or_404(user_id: int, session: SessionDep) -> User:
    user = (await session.get(User, user_id))
    if user is None:
        raise HTTPException(status_code=404, detail=f"user {user_id} not found")
    return user

UserDep = Annotated[UserOut, Depends(get_user_or_404)]

async def ensure_title_free(session: AsyncSession, user_id: int, title: str, exclude_id: int | None = None) -> None:
    stmt = (
        select(Task.id)
        .where(Task.user_id == user_id, func.lower(Task.title) == title.lower())
    )
    if exclude_id is not None:
        stmt = stmt.where(Task.id != exclude_id)
    task_id_with_same_name = (await session.scalars(stmt)).first()
    if task_id_with_same_name is not None:
        raise HTTPException(status_code=409, detail=f"task with title '{title}' already exists")

@app.post("/users", status_code=201)
async def create_user(body: UserIn, session: SessionDep) -> UserOut:
    user_id_with_same_name = (await session.scalars(select(User.id).where(User.name == body.name))).first()
    if user_id_with_same_name is not None:
        raise HTTPException(status_code=409, detail=f"user '{body.name}' already exists")

    user = User(name=body.name)
    session.add(user)
    await session.commit()
    return UserOut.model_validate(user)

@app.get("/users/stats")
async def get_users_stats(session: SessionDep) -> list[UserStats]:
    stmt = (
        select(User.name, func.count(Task.id), func.count(Task.id).filter(Task.done.is_(False)))
        .outerjoin(User.tasks)
        .group_by(User.id)
        .order_by(User.name)
    )
    results = (await session.execute(stmt)).all()
    return [UserStats(name=name, total=total, open=open_) for name, total, open_ in results]

@app.post("/users/{user_id}/tasks", status_code=201)
async def create_task(user: UserDep, body: TaskIn, session: SessionDep) -> TaskOut:
    await ensure_title_free(session, user_id=user.id, title=body.title)

    task = Task(title=body.title, priority=body.priority, description=body.description, user_id=user.id)
    session.add(task)
    await session.commit()
    return TaskOut.model_validate(task)

@app.get("/users/{user_id}/tasks")
async def get_tasks(user: UserDep, session: SessionDep, min_priority: int = 1, limit: int = Query(default=10, ge=1, le=100)) -> list[TaskOut]:
    stmt = (
        select(Task)
        .where(Task.user_id == user.id, Task.priority >= min_priority)
        .order_by(Task.id)
        .limit(limit)
    )
    tasks_row = (await session.scalars(stmt)).all()
    return [TaskOut.model_validate(task) for task in tasks_row]

@app.get("/tasks/{task_id}")
async def read_task(task: TaskDep) -> TaskOut:
    return TaskOut.model_validate(task)

@app.patch("/tasks/{task_id}")
async def update_task(task: TaskDep, session: SessionDep, patch: TaskPatch) -> TaskOut:
    changes = patch.model_dump(exclude_unset=True)

    if "title" in changes:
        await ensure_title_free(session, user_id=task.user_id, title=changes["title"], exclude_id=task.id)

    for key, value in changes.items():
        setattr(task, key, value)
    await session.commit()

    return TaskOut.model_validate(task)

@app.delete("/tasks/{task_id}", status_code=204)
async def delete_task(task: TaskDep, session: SessionDep) -> None:
    await session.delete(task)
    await session.commit()