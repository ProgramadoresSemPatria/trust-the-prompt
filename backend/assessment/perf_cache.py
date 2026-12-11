"""Cache curto para poll de GET /generation (evita merge/pipeline repetido)."""

from __future__ import annotations

import os
import threading
import time
from typing import Any

_GUARD = threading.Lock()
_CACHE: dict[tuple[str, str, int], tuple[float, dict[str, Any]]] = {}
_INVALIDATED: dict[str, float] = {}


def _ttl_seconds() -> float:
    ms = float(os.environ.get("GENERATION_POLL_CACHE_MS", "450"))
    return max(0.0, ms / 1000.0)


def bump_generation_cache(quiz_id: str) -> None:
    quiz_id = str(quiz_id or "")
    if not quiz_id:
        return
    now = time.time()
    with _GUARD:
        _INVALIDATED[quiz_id] = now
        stale = [key for key in _CACHE if key[0] == quiz_id]
        for key in stale:
            _CACHE.pop(key, None)


def get_generation_poll_cache(quiz_id: str, phase: str, after: int) -> dict[str, Any] | None:
    ttl = _ttl_seconds()
    if ttl <= 0:
        return None
    key = (str(quiz_id), str(phase or ""), int(after))
    now = time.time()
    with _GUARD:
        invalidated = float(_INVALIDATED.get(str(quiz_id), 0))
        row = _CACHE.get(key)
        if not row:
            return None
        stored_at, payload = row
        if invalidated > stored_at:
            _CACHE.pop(key, None)
            return None
        if now - stored_at > ttl:
            _CACHE.pop(key, None)
            return None
        return payload


def set_generation_poll_cache(quiz_id: str, phase: str, after: int, payload: dict[str, Any]) -> None:
    ttl = _ttl_seconds()
    if ttl <= 0:
        return
    key = (str(quiz_id), str(phase or ""), int(after))
    with _GUARD:
        _CACHE[key] = (time.time(), payload)