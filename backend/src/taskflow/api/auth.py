from datetime import timedelta
from typing import Annotated, Literal

from fastapi import APIRouter, Cookie, Depends, Response
from fastapi.security import OAuth2PasswordRequestForm

from taskflow.api.deps import ServiceDep, SettingsDep, check_login_rate_limit
from taskflow.config import Settings
from taskflow.errors import AuthError
from taskflow.schemas import Token
from taskflow.security import create_access_token
from taskflow.utils import days_to_sec

router = APIRouter(prefix="/api")

REFRESH_TOKEN_PATH = "/api/auth"
REFRESH_TOKEN_SAMESITE: Literal["lax", "strict", "none"] | None = "strict"
REFRESH_TOKEN_HTTPONLY = True
REFRESH_TOKEN_SECURE = True


def _create_access(user_id: int, settings: Settings) -> str:
    secret = settings.secret_key.get_secret_value()
    expires_delta = timedelta(minutes=settings.access_token_expire_minutes)
    return create_access_token(user_id=user_id, secret=secret, expires_delta=expires_delta)


def _set_refresh_cookie(response: Response, token: str, max_age: int) -> None:
    response.set_cookie(
        key="refresh_token",
        value=token,
        httponly=REFRESH_TOKEN_HTTPONLY,
        secure=REFRESH_TOKEN_SECURE,
        samesite=REFRESH_TOKEN_SAMESITE,
        path=REFRESH_TOKEN_PATH,
        max_age=max_age,
    )


def _delete_refresh_cookie(response: Response) -> None:
    response.delete_cookie(
        key="refresh_token",
        httponly=REFRESH_TOKEN_HTTPONLY,
        secure=REFRESH_TOKEN_SECURE,
        samesite=REFRESH_TOKEN_SAMESITE,
        path=REFRESH_TOKEN_PATH,
    )


@router.post("/auth/token", dependencies=[Depends(check_login_rate_limit)])
async def auth_token(
    response: Response,
    form: Annotated[OAuth2PasswordRequestForm, Depends()],
    service: ServiceDep,
    settings: SettingsDep,
) -> Token:
    user = await service.authenticate(form.username, form.password)
    refresh_token = await service.issue_refresh_token(user)
    _set_refresh_cookie(
        response=response,
        token=refresh_token,
        max_age=days_to_sec(settings.refresh_token_expire_days),
    )
    access_token = _create_access(user_id=user.id, settings=settings)
    return Token(access_token=access_token)


@router.post("/auth/refresh")
async def auth_refresh(
    response: Response,
    service: ServiceDep,
    settings: SettingsDep,
    refresh_token: Annotated[str | None, Cookie()] = None,
) -> Token:
    if refresh_token is None:
        raise AuthError("Refresh token is invalid")
    new_refresh_token, user_id = await service.update_refresh_token(refresh_token)
    _set_refresh_cookie(
        response=response,
        token=new_refresh_token,
        max_age=days_to_sec(settings.refresh_token_expire_days),
    )
    access_token = _create_access(user_id=user_id, settings=settings)
    return Token(access_token=access_token)


@router.post("/auth/logout", status_code=204)
async def auth_logout(
    response: Response, service: ServiceDep, refresh_token: Annotated[str | None, Cookie()] = None
) -> None:
    if refresh_token is not None:
        await service.revoke_refresh_token(refresh_token)
    _delete_refresh_cookie(response)
