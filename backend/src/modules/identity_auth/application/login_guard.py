"""Limite em memória de logins falhos por IP e e-mail. Some se o processo reiniciar."""

from time import time

WINDOW = 15 * 60
MAX_FAILURES = 8
_hits: dict[str, list[float]] = {}


def reset() -> None:
    _hits.clear()


def _make_key(ip: str | None, email: str | None = None) -> str:
    ip_part = (ip or "unknown").strip() or "unknown"
    if email is None:
        return ip_part
    email_part = email.strip().lower()
    return f"{ip_part}:{email_part}" if email_part else ip_part


def _prune(key: str, now: float) -> list[float]:
    stamps = [stamp for stamp in _hits.get(key, []) if now - stamp < WINDOW]
    if stamps:
        _hits[key] = stamps
    else:
        _hits.pop(key, None)
    return stamps


def blocked(ip: str | None, email: str | None = None) -> bool:
    key = _make_key(ip, email)
    return len(_prune(key, time())) >= MAX_FAILURES


def note_failure(ip: str | None, email: str | None = None) -> None:
    key = _make_key(ip, email)
    now = time()
    stamps = _prune(key, now)
    stamps.append(now)
    _hits[key] = stamps


def clear_failures(ip: str | None, email: str | None = None) -> None:
    key = _make_key(ip, email)
    _hits.pop(key, None)
