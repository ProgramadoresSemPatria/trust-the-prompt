"""Cliente HTTP compartilhado para o provedor LLM (keep-alive)."""

from __future__ import annotations

import json
import logging
import os
import threading
from typing import Any

import httpx

logger = logging.getLogger(__name__)

_LLM_MAX_CONCURRENCY = max(1, int(os.environ.get("LLM_MAX_CONCURRENCY", "4")))
_LLM_SEMAPHORE = threading.Semaphore(_LLM_MAX_CONCURRENCY)
_CLIENT: httpx.Client | None = None
_CLIENT_GUARD = threading.Lock()


def _client() -> httpx.Client:
    global _CLIENT
    with _CLIENT_GUARD:
        if _CLIENT is None:
            use_h2 = os.environ.get("USE_HTTPX_HTTP2", "false").lower() in ("1", "true", "yes")
            _CLIENT = httpx.Client(
                timeout=httpx.Timeout(90.0, connect=15.0),
                limits=httpx.Limits(max_keepalive_connections=12, max_connections=24),
                http2=use_h2,
            )
        return _CLIENT


def chat_completions_post(
    url: str,
    *,
    headers: dict[str, str],
    body: dict[str, Any],
) -> tuple[int, dict[str, Any], bytes]:
    """POST chat/completions; retorna (status_code, json_ou_vazio, raw_error_body)."""
    encoded = json.dumps(body).encode("utf-8")
    with _LLM_SEMAPHORE:
        response = _client().post(url, content=encoded, headers=headers)
    try:
        data = response.json()
    except (json.JSONDecodeError, ValueError):
        data = {}
    return response.status_code, data, response.content


def close_client() -> None:
    global _CLIENT
    with _CLIENT_GUARD:
        if _CLIENT is not None:
            try:
                _CLIENT.close()
            except Exception:
                pass
            _CLIENT = None