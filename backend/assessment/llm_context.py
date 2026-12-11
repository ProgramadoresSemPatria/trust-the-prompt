"""Contexto opcional para logs estruturados de chamadas LLM (phase/slot/session)."""

from __future__ import annotations

import contextvars
from dataclasses import dataclass

_LLM_CTX: contextvars.ContextVar["LlmCallContext | None"] = contextvars.ContextVar("llm_call_context", default=None)


@dataclass(frozen=True)
class LlmCallContext:
    session_id: str = ""
    phase: str = ""
    slot: int = -1
    request_started_perf: float = 0.0


def set_llm_context(
    *,
    session_id: str = "",
    phase: str = "",
    slot: int = -1,
    request_started_perf: float = 0.0,
) -> contextvars.Token:
    return _LLM_CTX.set(
        LlmCallContext(
            session_id=str(session_id or ""),
            phase=str(phase or ""),
            slot=int(slot),
            request_started_perf=float(request_started_perf or 0.0),
        )
    )


def reset_llm_context(token: contextvars.Token) -> None:
    _LLM_CTX.reset(token)


def get_llm_context() -> LlmCallContext | None:
    return _LLM_CTX.get()
