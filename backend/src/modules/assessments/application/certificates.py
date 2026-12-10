import hashlib
import hmac
import json
from datetime import datetime, timedelta, timezone
from typing import Literal

from src.config.settings import get_settings


def certificate_status(expires_at: datetime | str | None) -> Literal["valid", "expired"]:
    if not expires_at:
        return "valid"
    if isinstance(expires_at, str):
        try:
            expires_at = datetime.fromisoformat(expires_at.replace("Z", "+00:00"))
        except ValueError:
            return "valid"
    if expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=timezone.utc)
    return "expired" if expires_at <= datetime.now(timezone.utc) else "valid"


def canonical(payload: dict) -> bytes:
    return json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")


def sign_payload(payload: dict) -> tuple[str, str]:
    raw = canonical(payload)
    digest = hashlib.sha256(raw).hexdigest()
    secret = get_settings().jwt_secret_key.encode("utf-8")
    signature = hmac.new(secret, digest.encode("utf-8"), hashlib.sha256).hexdigest()
    return digest, signature


def valid_until(days: int = 180) -> datetime:
    return datetime.now(timezone.utc) + timedelta(days=days)


def verify_signature(payload: dict, payload_hash: str, signature: str) -> bool:
    digest, expected = sign_payload(payload)
    return hmac.compare_digest(digest, payload_hash) and hmac.compare_digest(expected, signature)
