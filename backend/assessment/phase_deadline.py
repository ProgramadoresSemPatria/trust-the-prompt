"""Deadline por fase: ao estourar, usar fallback nos slots pendentes."""

from __future__ import annotations

import os
import time


def fast_assessment_enabled() -> bool:
    return os.environ.get("FAST_ASSESSMENT", "0").lower() in ("1", "true", "yes")


def phase_deadline_seconds() -> float | None:
    raw = os.environ.get("PHASE_GENERATION_DEADLINE_SEC", "").strip()
    if not raw and fast_assessment_enabled():
        return 10.0
    if not raw:
        return None
    try:
        value = float(raw)
    except ValueError:
        return None
    return value if value > 0 else None


def phase_deadline_at(started: float | None = None) -> float | None:
    seconds = phase_deadline_seconds()
    if seconds is None:
        return None
    base = started if started is not None else time.time()
    return base + seconds


def deadline_exceeded(deadline_at: float | None) -> bool:
    return deadline_at is not None and time.time() >= deadline_at