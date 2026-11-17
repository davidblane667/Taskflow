from datetime import timedelta
from typing import Annotated

from fastapi import APIRouter, Depends
from fastapi.security import OAuth2PasswordRequestForm

from taskflow.api.deps import ServiceDep, SettingsDep
from taskflow.schemas import Token
from taskflow.security import create_access_token

router = APIRouter()

@router.post("/auth/token")
async def auth_token(form: Annotated[OAuth2PasswordRequestForm, Depends()], service: ServiceDep, settings: SettingsDep) -> Token:
    user = await service.authenticate(form.username, form.password)
    token = create_access_token(user_id=user.id, secret=settings.secret_key.get_secret_value(), expires_delta=timedelta(minutes=settings.access_token_expire_minutes))

    return Token(access_token=token, token_type="bearer")