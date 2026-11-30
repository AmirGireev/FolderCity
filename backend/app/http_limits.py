# Rate limits per client for the expensive endpoints and the list of allowed website addresses (CORS).
from __future__ import annotations

import os
from functools import lru_cache

from fastapi import HTTPException, Request

from .ai.limits import RateLimiter

DEFAULT_ORIGIN = "http://localhost:3000"


def allowed_origins() -> list[str]:
    raw = os.environ.get("FRONTEND_ORIGINS", DEFAULT_ORIGIN)
    return [origin.strip().rstrip("/") for origin in raw.split(",") if origin.strip()]


def _int_env(name: str, default: int) -> int:
    try:
        return int(os.environ.get(name, default))
    except ValueError:
        return default


@lru_cache(maxsize=1)
def import_limiter() -> RateLimiter:
    return RateLimiter([(_int_env("IMPORT_LIMIT_PER_HOUR", 20), 3_600)])


@lru_cache(maxsize=1)
def city_limiter() -> RateLimiter:
    return RateLimiter([(_int_env("CITY_LIMIT_PER_HOUR", 60), 3_600)])


def client_key(request: Request) -> str:
    return request.client.host if request.client else "unknown"


def enforce(limiter: RateLimiter, request: Request) -> None:
    retry_after = limiter.check(client_key(request))
    if retry_after is not None:
        raise HTTPException(
            status_code=429,
            detail=f"Too many requests. Try again in {retry_after} seconds.",
            headers={"Retry-After": str(retry_after)},
        )
