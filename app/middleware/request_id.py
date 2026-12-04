import re
import time
import uuid

import structlog
from fastapi import Request


SAFE_REQUEST_ID = re.compile(r"^[A-Za-z0-9_-]{1,64}$")


async def request_id_middleware(request: Request, call_next):
    structlog.contextvars.clear_contextvars()

    supplied_id = request.headers.get("X-Request-ID")
    request_id = supplied_id if supplied_id and SAFE_REQUEST_ID.fullmatch(supplied_id) else uuid.uuid4().hex
    structlog.contextvars.bind_contextvars(request_id=request_id)

    logger = structlog.get_logger("netpulse.request")
    started = time.perf_counter()
    status_code = 500

    try:
        response = await call_next(request)
        status_code = response.status_code
        response.headers["X-Request-ID"] = request_id
        return response
    except Exception as error:
        logger.exception(
            "unexpected_request_error",
            exception_type=type(error).__name__,
        )
        raise
    finally:
        elapsed_ms = round((time.perf_counter() - started) * 1000, 3)
        route = request.scope.get("route")
        path_template = getattr(route, "path", None) or request.url.path
        logger.info(
            "request_completed",
            method=request.method,
            path_template=path_template,
            status_code=status_code,
            duration_ms=elapsed_ms,
        )
        structlog.contextvars.clear_contextvars()
