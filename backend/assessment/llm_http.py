"""Cliente HTTP compartilhado para o provedor LLM (keep-alive)."""

from __future__ import annotations

import json
import logging
import os
import threading
import time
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
    stream: bool = False,
) -> tuple[int, dict[str, Any], bytes]:
    """POST chat/completions; retorna (status_code, json_ou_vazio, raw_error_body)."""
    encoded = json.dumps(body).encode("utf-8")
    with _LLM_SEMAPHORE:
        client = _client()
        if not stream:
            response = client.post(url, content=encoded, headers=headers)
            status_code = response.status_code
            raw = response.content
            try:
                data = response.json()
            except (json.JSONDecodeError, ValueError):
                data = {}
            return status_code, data, raw

        content_parts: list[str] = []
        usage: dict[str, Any] = {}
        stream_started = time.perf_counter()
        first_chunk_logged = False
        with client.stream(
            "POST",
            url,
            content=encoded,
            headers=headers,
            timeout=httpx.Timeout(300.0, connect=15.0),
        ) as response:
            status_code = response.status_code
            if status_code != 200:
                raw = response.read()
                try:
                    data = json.loads(raw.decode("utf-8", errors="replace"))
                except (json.JSONDecodeError, ValueError):
                    data = {}
                return status_code, data, raw

            content_type = response.headers.get("content-type", "").lower()
            if "text/event-stream" not in content_type:
                raw = response.read()
                try:
                    data = json.loads(raw.decode("utf-8", errors="replace"))
                except (json.JSONDecodeError, ValueError):
                    data = {}
                return status_code, data, raw

            for line in response.iter_lines():
                if not line.startswith("data:"):
                    continue
                event_data = line[5:].strip()
                if not event_data or event_data == "[DONE]":
                    if event_data == "[DONE]":
                        break
                    continue
                try:
                    chunk = json.loads(event_data)
                except (json.JSONDecodeError, ValueError):
                    continue
                if not first_chunk_logged:
                    first_chunk_logged = True
                    try:
                        from llm_context import get_llm_context

                        context = get_llm_context()
                    except Exception:
                        context = None
                    phase = str(getattr(context, "phase", "") or "unknown")
                    quiz_id = str(getattr(context, "session_id", "") or "-")
                    slot = int(getattr(context, "slot", -1)) + 1
                    first_chunk_ms = int((time.perf_counter() - stream_started) * 1000)
                    logger.info(
                        "%s_llm_first_stream_chunk quiz_id=%s slot=%s ms=%s",
                        phase,
                        quiz_id,
                        slot,
                        first_chunk_ms,
                    )
                    print(
                        f"[{phase}-llm] primeiro chunk do provedor quiz_id={quiz_id} slot={slot} tempo_ms={first_chunk_ms}",
                        flush=True,
                    )
                chunk_usage = chunk.get("usage")
                if isinstance(chunk_usage, dict):
                    usage = chunk_usage
                for choice in chunk.get("choices") or []:
                    delta = choice.get("delta") or {}
                    text = delta.get("content")
                    if isinstance(text, str) and text:
                        content_parts.append(text)

        data = {
            "choices": [{"message": {"content": "".join(content_parts)}}],
            "usage": usage,
        }
        return status_code, data, b""


def close_client() -> None:
    global _CLIENT
    with _CLIENT_GUARD:
        if _CLIENT is not None:
            try:
                _CLIENT.close()
            except Exception:
                pass
            _CLIENT = None
