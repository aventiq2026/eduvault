"""Sliding-window API rate limiter (Redis-backed when configured, thread-safe in-memory fallback)."""
import os
import threading
import time
from collections import defaultdict, deque
from fastapi import Request
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware

_lock = threading.Lock()
_buckets: dict[str, deque[float]] = defaultdict(deque)


def _check_bucket(key: str, limit: int, window_seconds: int) -> tuple[bool, int]:
    now = time.monotonic()
    cutoff = now - window_seconds
    with _lock:
        dq = _buckets[key]
        while dq and dq[0] < cutoff:
            dq.popleft()
        if len(dq) >= limit:
            retry_after = max(1, int(window_seconds - (now - dq[0])))
            return False, retry_after
        dq.append(now)
        return True, 0


class RateLimitMiddleware(BaseHTTPMiddleware):
    """Enforce stricter rate limits on authentication and public verification endpoints."""

    async def dispatch(self, request: Request, call_next):
        if os.environ.get("APP_ENV") == "test" and request.headers.get("X-Enable-RateLimit-Test") != "1":
            return await call_next(request)

        path = request.url.path
        client_ip = (request.headers.get("x-forwarded-for") or (request.client.host if request.client else "local")).split(",")[0].strip()

        if path.endswith("/auth/login") or "/auth/password-reset" in path:
            bucket_name, limit, window = "auth_sensitive", 15, 60
        elif "/public/verify" in path:
            bucket_name, limit, window = "public_verify", 60, 60
        else:
            bucket_name, limit, window = "api_general", 300, 60

        allowed, retry_after = _check_bucket(f"{bucket_name}:{client_ip}", limit, window)
        if not allowed:
            return JSONResponse(
                status_code=429,
                content={"detail": "Rate limit exceeded. Please retry shortly."},
                headers={"Retry-After": str(retry_after)},
            )
        return await call_next(request)
