from datetime import datetime, timedelta, timezone
from typing import Any

import jwt
from jwt import InvalidTokenError

from src.config.settings import get_settings


class TokenError(Exception):
    """Erro lançado quando um token JWT é inválido, expirado ou do tipo incorreto."""


def _create_token(subject: str, role: str, token_type: str, expires_delta: timedelta, version: int = 0) -> str:
    settings = get_settings()
    now = datetime.now(timezone.utc)
    payload: dict[str, Any] = {
        "sub": subject,
        "role": role,
        "type": token_type,
        "ver": int(version),
        "iat": int(now.timestamp()),
        "exp": int((now + expires_delta).timestamp()),
    }
    return jwt.encode(payload, settings.jwt_secret_key, algorithm=settings.jwt_algorithm)


def create_access_token(user_id: str, role: str, version: int = 0) -> str:
    settings = get_settings()
    return _create_token(
        subject=user_id,
        role=role,
        token_type="access",
        expires_delta=timedelta(minutes=settings.jwt_access_token_expire_minutes),
        version=version,
    )


def create_refresh_token(user_id: str, role: str, version: int = 0) -> str:
    settings = get_settings()
    return _create_token(
        subject=user_id,
        role=role,
        token_type="refresh",
        expires_delta=timedelta(days=settings.jwt_refresh_token_expire_days),
        version=version,
    )


def decode_token(token: str, expected_type: str) -> dict[str, Any]:
    settings = get_settings()
    try:
        payload = jwt.decode(
            token,
            settings.jwt_secret_key,
            algorithms=[settings.jwt_algorithm],
        )
    except InvalidTokenError as exc:
        raise TokenError("Token inválido ou expirado.") from exc

    if payload.get("type") != expected_type:
        raise TokenError("Tipo de token inválido para esta operação.")

    if not payload.get("sub"):
        raise TokenError("Token sem identificador de usuário.")

    return payload
