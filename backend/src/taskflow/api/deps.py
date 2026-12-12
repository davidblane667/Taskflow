from datetime import timedelta
from typing import Annotated

import jwt
from fastapi import Depends, Request
from fastapi.security import OAuth2PasswordBearer, OAuth2PasswordRequestForm

from taskflow.config import get_settings, Settings
from taskflow.db import SessionDep
from taskflow.errors import AuthError, NotFoundError, RateLimitError
from taskflow.models import User
from taskflow.ratelimit import RateLimiter, RedisRateLimiter
from taskflow.repository import SqlAlchemyRepository, Repository
from taskflow.security import decode_access_token
from taskflow.service import MainService

SettingsDep = Annotated[Settings, Depends(get_settings)]


async def get_repository(session: SessionDep) -> Repository:
    return SqlAlchemyRepository(session)


async def get_service(
    repo: Annotated[Repository, Depends(get_repository)], settings: SettingsDep
) -> MainService:
    return MainService(repo, timedelta(days=settings.refresh_token_expire_days))


ServiceDep = Annotated[MainService, Depends(get_service)]

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/auth/token")


async def get_current_user(
    token: Annotated[str, Depends(oauth2_scheme)], service: ServiceDep, settings: SettingsDep
) -> User:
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


async def get_ratelimiter(request: Request) -> RateLimiter:
    return RedisRateLimiter(request.app.state.redis)


RateLimiterDep = Annotated[RateLimiter, Depends(get_ratelimiter)]


async def check_login_rate_limit(
    request: Request,
    form: Annotated[OAuth2PasswordRequestForm, Depends()],
    settings: SettingsDep,
    ratelimiter: RateLimiterDep,
) -> None:
    client = request.client
    user_ip = "unknown" if client is None else client.host
    user_login = form.username.lower()
    key_ip = f"login:ip:{user_ip}"
    key_pair = f"login:pair:{user_ip}:{user_login}"
    ip_limit_decision = await ratelimiter.hit(
        key=key_ip, limit=settings.login_ip_limit, window=settings.login_window_seconds
    )
    pair_limit_decision = await ratelimiter.hit(
        key=key_pair, limit=settings.login_pair_limit, window=settings.login_window_seconds
    )
    if not ip_limit_decision.allowed or not pair_limit_decision.allowed:
        retry_after = max(ip_limit_decision.retry_after, pair_limit_decision.retry_after)
        raise RateLimitError(retry_after)
