"""Limite em memória de logins falhos por IP. Some se o processo reiniciar."""

from time import time

WINDOW = 15 * 60
MAX_FAILURES = 8
_hits: dict[str, list[float]] = {}


def reset() -> None:
    _hits.clear()


def _prune(key: str, now: float) -> list[float]:
    stamps = [stamp for stamp in _hits.get(key, []) if now - stamp < WINDOW]
    if stamps:
        _hits[key] = stamps
    else:
        _hits.pop(key, None)
    return stamps


def blocked(ip: str | None) -> bool:
    key = ip or "unknown"
    return len(_prune(key, time())) >= MAX_FAILURES


def note_failure(ip: str | None) -> None:
    key = ip or "unknown"
    now = time()
    stamps = _prune(key, now)
    stamps.append(now)
    _hits[key] = stamps


def clear_failures(ip: str | None) -> None:
    key = ip or "unknown"
    _hits.pop(key, None)
