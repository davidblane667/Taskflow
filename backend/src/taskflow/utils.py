import re
from datetime import datetime, timezone, timedelta

_REQUEST_ID_RE = re.compile(r"[A-Za-z0-9-]{1,64}")


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def days_to_sec(expire_days: int) -> int:
    return int(timedelta(days=expire_days).total_seconds())


def check_request_id_header(header_value: str) -> bool:
    return _REQUEST_ID_RE.fullmatch(header_value) is not None
