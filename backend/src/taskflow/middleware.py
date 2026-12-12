import logging
import time
import uuid
from collections.abc import Awaitable, Callable

from fastapi import Request, Response

from taskflow.utils import check_request_id_header

log = logging.getLogger("taskflow.access")


async def request_id_and_log(
    request: Request, call_next: Callable[[Request], Awaitable[Response]]
) -> Response:
    start = time.perf_counter()
    existing_request_id = request.headers.get("X-Request-ID")
    if existing_request_id is not None and check_request_id_header(existing_request_id):
        request_id = existing_request_id
    else:
        request_id = uuid.uuid4().hex
    status_code = 500
    try:
        response = await call_next(request)
        response.headers["X-Request-ID"] = request_id
        status_code = response.status_code
        return response
    finally:
        duration = (time.perf_counter() - start) * 1000
        log.info(
            "method=%s path=%s status=%s duration=%s request_id=%s",
            request.method,
            request.url.path,
            status_code,
            f"{duration:.4f}",
            request_id,
        )
