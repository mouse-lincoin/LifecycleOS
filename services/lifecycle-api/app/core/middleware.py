import time
from collections.abc import Callable

from fastapi import Request, Response
from starlette.middleware.base import BaseHTTPMiddleware

from app.core.logging import (
    lifecycle_run_id_var,
    new_request_id,
    request_id_var,
    trace_id_var,
)


class CorrelationMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next: Callable) -> Response:
        request_id = request.headers.get("X-Request-Id") or new_request_id()
        trace_id = request.headers.get("X-Trace-Id")
        lifecycle_run_id = request.headers.get("X-Lifecycle-Run-Id")

        request_id_token = request_id_var.set(request_id)
        trace_token = trace_id_var.set(trace_id) if trace_id else None
        lifecycle_token = lifecycle_run_id_var.set(lifecycle_run_id) if lifecycle_run_id else None

        start = time.perf_counter()
        try:
            response = await call_next(request)
        finally:
            request_id_var.reset(request_id_token)
            if trace_token is not None:
                trace_id_var.reset(trace_token)
            if lifecycle_token is not None:
                lifecycle_run_id_var.reset(lifecycle_token)

        duration_ms = round((time.perf_counter() - start) * 1000, 2)
        response.headers["X-Request-Id"] = request_id
        if trace_id:
            response.headers["X-Trace-Id"] = trace_id

        import logging

        logger = logging.getLogger("lifecycle.api")
        extra = {
            "event": "http_request",
            "method": request.method,
            "path": request.url.path,
            "status_code": response.status_code,
            "duration_ms": duration_ms,
        }
        logger.info("request completed", extra=extra)
        return response
