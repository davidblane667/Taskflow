from datetime import datetime

from sqlalchemy import ForeignKey, DateTime, Index, func
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship, MappedAsDataclass

IX_TASKS_USER_ID_LOWER_TITLE = "ix_unique_tasks_user_id_title"


class Base(MappedAsDataclass, DeclarativeBase):
    pass


class RefreshToken(Base):
    __tablename__ = "refresh_tokens"
    id: Mapped[int] = mapped_column(primary_key=True, init=False)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    token_hash: Mapped[str] = mapped_column(unique=True, index=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    revoked: Mapped[bool] = mapped_column(default=False)


class User(Base):
    __tablename__ = "users"
    id: Mapped[int] = mapped_column(primary_key=True, init=False)
    name: Mapped[str] = mapped_column(unique=True)
    hashed_password: Mapped[str] = mapped_column(repr=False)
    tasks: Mapped[list["Task"]] = relationship(
        back_populates="user", init=False, lazy="raise", repr=False
    )


class Task(Base):
    __tablename__ = "tasks"
    id: Mapped[int] = mapped_column(primary_key=True, init=False)
    title: Mapped[str]
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    description: Mapped[str | None] = mapped_column(default=None)
    priority: Mapped[int] = mapped_column(default=3)
    done: Mapped[bool] = mapped_column(default=False)
    user: Mapped["User"] = relationship(
        back_populates="tasks", init=False, lazy="raise", repr=False
    )


Index(IX_TASKS_USER_ID_LOWER_TITLE, Task.user_id, func.lower(Task.title), unique=True)
