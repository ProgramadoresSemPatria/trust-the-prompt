"""Limite em memória de logins falhos por IP. Some se o processo reiniciar."""

from time import time

WINDOW = 15 * 60
MAX_FAILURES = 8
_hits: dict[str, list[float]] = {}


def reset() -> None:
    _hits.clear()


def blocked(ip: str | None) -> bool:
    key = ip or "unknown"
    now = time()
    stamps = [stamp for stamp in _hits.get(key, []) if now - stamp < WINDOW]
    _hits[key] = stamps
    return len(stamps) >= MAX_FAILURES


def note_failure(ip: str | None) -> None:
    key = ip or "unknown"
    now = time()
    stamps = [stamp for stamp in _hits.get(key, []) if now - stamp < WINDOW]
    stamps.append(now)
    _hits[key] = stamps
