from collections.abc import Mapping
from types import MappingProxyType


class DomainError(Exception):
    """Базовая ошибка бизнес-логики."""

    status_code = 500
    headers: Mapping[str, str] = MappingProxyType({})


class NotFoundError(DomainError):
    status_code = 404


class ConflictError(DomainError):
    status_code = 409


class AuthError(DomainError):
    status_code = 401
    headers: Mapping[str, str] = MappingProxyType({"WWW-Authenticate": "Bearer"})


class TitleTakenError(ConflictError):
    """Ошибка для занятого title"""


class RateLimitError(DomainError):
    status_code = 429

    def __init__(self, retry_after: int) -> None:
        super().__init__("Too many requests")
        self.headers = {"Retry-After": str(retry_after)}
