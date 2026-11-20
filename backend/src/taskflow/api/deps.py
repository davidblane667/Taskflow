from datetime import timedelta
from typing import Annotated

import jwt
from fastapi import Depends
from fastapi.security import OAuth2PasswordBearer

from taskflow.config import get_settings, Settings
from taskflow.db import SessionDep
from taskflow.errors import AuthError, NotFoundError
from taskflow.models import User
from taskflow.repository import SqlAlchemyRepository, Repository
from taskflow.security import decode_access_token
from taskflow.service import MainService

SettingsDep = Annotated[Settings, Depends(get_settings)]

async def get_repository(session: SessionDep) -> Repository:
    return SqlAlchemyRepository(session)

async def get_service(repo: Annotated[Repository, Depends(get_repository)], settings: SettingsDep) -> MainService:
    return MainService(repo, timedelta(days=settings.refresh_token_expire_days))

ServiceDep = Annotated[MainService, Depends(get_service)]

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/auth/token")

async def get_current_user(token: Annotated[str, Depends(oauth2_scheme)], service: ServiceDep, settings: SettingsDep) -> User:
    try:
        user_id = decode_access_token(token, secret=settings.secret_key.get_secret_value())
    except jwt.InvalidTokenError:
        raise AuthError("Could not validate credentials") from None
    try:
        user = await service.get_user(user_id)
    except NotFoundError:
        raise AuthError("Could not validate credentials") from None
    return user

CurrentUserDep = Annotated[User, Depends(get_current_user)]