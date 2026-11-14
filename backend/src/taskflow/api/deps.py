from typing import Annotated

from fastapi import Depends

from taskflow.db import SessionDep
from taskflow.repository import SqlAlchemyRepository, Repository
from taskflow.service import MainService


async def get_repository(session: SessionDep) -> Repository:
    return SqlAlchemyRepository(session)

async def get_service(repo: Annotated[Repository, Depends(get_repository)]) -> MainService:
    return MainService(repo)

ServiceDep = Annotated[MainService, Depends(get_service)]