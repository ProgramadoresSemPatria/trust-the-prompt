"""Assinatura assimétrica Ed25519 para certificados verificáveis (com suporte a HMAC legado)."""

import hashlib
import hmac
import json
from datetime import datetime, timedelta, timezone
from typing import Literal

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from src.config.settings import get_settings

ED25519_PREFIX = "ed25519:"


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


def _private_key() -> Ed25519PrivateKey:
    settings = get_settings()
    raw_pem = (settings.certificate_private_key_pem or "").strip()
    if raw_pem:
        normalized = raw_pem.replace("\\n", "\n").encode("utf-8")
        loaded = serialization.load_pem_private_key(normalized, password=None)
        if not isinstance(loaded, Ed25519PrivateKey):
            raise ValueError("CERTIFICATE_PRIVATE_KEY_PEM precisa ser uma chave privada Ed25519.")
        return loaded
    # Em desenvolvimento, deriva chave Ed25519 determinística separada da chave JWT.
    seed = hashlib.sha256(f"ttp-cert-ed25519:{settings.jwt_secret_key}".encode("utf-8")).digest()
    return Ed25519PrivateKey.from_private_bytes(seed)


def public_key_pem() -> str:
    pub = _private_key().public_key()
    return pub.public_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PublicFormat.SubjectPublicKeyInfo,
    ).decode("utf-8")


def public_key_fingerprint() -> str:
    pub = _private_key().public_key()
    raw = pub.public_bytes(
        encoding=serialization.Encoding.Raw,
        format=serialization.PublicFormat.Raw,
    )
    return hashlib.sha256(raw).hexdigest()[:16]


def signature_algorithm(signature: str) -> str:
    return "Ed25519" if str(signature or "").startswith(ED25519_PREFIX) else "HMAC-SHA256"


def _legacy_hmac_signature(digest: str) -> str:
    secret = get_settings().jwt_secret_key.encode("utf-8")
    return hmac.new(secret, digest.encode("utf-8"), hashlib.sha256).hexdigest()


def sign_payload(payload: dict) -> tuple[str, str]:
    raw = canonical(payload)
    digest = hashlib.sha256(raw).hexdigest()
    sig_bytes = _private_key().sign(digest.encode("utf-8"))
    return digest, f"{ED25519_PREFIX}{sig_bytes.hex()}"


def valid_until(days: int = 180) -> datetime:
    return datetime.now(timezone.utc) + timedelta(days=days)


def verify_signature(payload: dict, payload_hash: str, signature: str) -> bool:
    digest = hashlib.sha256(canonical(payload)).hexdigest()
    if not hmac.compare_digest(digest, payload_hash):
        return False
    if str(signature or "").startswith(ED25519_PREFIX):
        hex_sig = signature[len(ED25519_PREFIX) :]
        try:
            sig_bytes = bytes.fromhex(hex_sig)
        except ValueError:
            return False
        try:
            _private_key().public_key().verify(sig_bytes, digest.encode("utf-8"))
            return True
        except InvalidSignature:
            return False
    expected = _legacy_hmac_signature(digest)
    return hmac.compare_digest(expected, signature)
