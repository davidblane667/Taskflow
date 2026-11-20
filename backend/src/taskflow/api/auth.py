from datetime import timedelta
from typing import Annotated

from fastapi import APIRouter, Depends
from fastapi.security import OAuth2PasswordRequestForm

from taskflow.api.deps import ServiceDep, SettingsDep
from taskflow.config import Settings
from taskflow.schemas import Token, RefreshIn
from taskflow.security import create_access_token

router = APIRouter()

def _create_access(user_id: int, settings: Settings) -> str:
    secret = settings.secret_key.get_secret_value()
    expires_delta = timedelta(minutes=settings.access_token_expire_minutes)
    return create_access_token(user_id=user_id, secret=secret, expires_delta=expires_delta)

@router.post("/auth/token")
async def auth_token(form: Annotated[OAuth2PasswordRequestForm, Depends()], service: ServiceDep, settings: SettingsDep) -> Token:
    user = await service.authenticate(form.username, form.password)
    refresh_token = await service.issue_refresh_token(user)
    access_token = _create_access(user_id=user.id, settings=settings)
    return Token(access_token=access_token, refresh_token=refresh_token)

@router.post("/auth/refresh")
async def auth_refresh(body: RefreshIn, service: ServiceDep, settings: SettingsDep) -> Token:
    refresh_token, user_id = await service.update_refresh_token(body.refresh_token)
    access_token = _create_access(user_id=user_id, settings=settings)
    return Token(access_token=access_token, refresh_token=refresh_token)

@router.post("/auth/logout", status_code=204)
async def auth_logout(body: RefreshIn, service: ServiceDep) -> None:
    await service.revoke_refresh_token(body.refresh_token)