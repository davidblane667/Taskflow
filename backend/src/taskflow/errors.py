class DomainError(Exception):
    """Базовая ошибка бизнес-логики."""
    status_code = 500

class NotFoundError(DomainError):
    status_code = 404

class ConflictError(DomainError):
    status_code = 409
