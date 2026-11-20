from datetime import datetime, timezone, timedelta


def utc_now() -> datetime:
    return datetime.now(timezone.utc)

def days_to_sec(expire_days: int) -> int:
    return int(timedelta(days=expire_days).total_seconds())