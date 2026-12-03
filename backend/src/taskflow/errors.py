class DomainError(Exception):
    """Базовая ошибка бизнес-логики."""
    status_code = 500
    headers: dict[str, str] = {}

class NotFoundError(DomainError):
    status_code = 404

class ConflictError(DomainError):
    status_code = 409

class AuthError(DomainError):
    status_code = 401
    headers = {"WWW-Authenticate": "Bearer"}

class TitleTakenError(ConflictError):
    """Ошибка для занятого title"""