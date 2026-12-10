"""Integração de verificação de identidade (KYC) via Didit."""

import hashlib
import hmac

import httpx

from src.config.settings import get_settings


class DiditError(Exception):
    """Erro de configuração, autenticação ou comunicação com a Didit."""

    def __init__(self, message: str, status_code: int = 503):
        super().__init__(message)
        self.message = message
        self.status_code = status_code


def create_kyc_session(user_id: str, callback_url: str | None = None) -> dict[str, str]:
    """Cria uma sessão de verificação na Didit e retorna session_id e verification_url."""
    settings = get_settings()
    if not settings.didit_enabled:
        raise DiditError(
            "Verificação de identidade (KYC) ainda não está ativada neste servidor.",
            status_code=503,
        )

    url = f"{settings.didit_api_url.rstrip('/')}/v3/session/"
    payload: dict[str, str] = {
        "workflow_id": settings.didit_workflow_id,
        "vendor_data": user_id,
    }
    callback = (callback_url or settings.didit_callback_url or "").strip()
    if callback:
        payload["callback"] = callback

    try:
        response = httpx.post(
            url,
            json=payload,
            headers={"x-api-key": settings.didit_api_key, "Content-Type": "application/json"},
            timeout=settings.didit_timeout_seconds,
        )
        response.raise_for_status()
        data = response.json()
    except (httpx.HTTPError, ValueError) as exc:
        raise DiditError(
            "Não foi possível iniciar a verificação de identidade agora. Tente novamente em instantes.",
            status_code=503,
        ) from exc

    session_id = str(data.get("session_id") or data.get("id") or "").strip()
    verification_url = str(data.get("url") or data.get("verification_url") or "").strip()
    if not session_id or not verification_url:
        raise DiditError("Resposta inesperada do provedor de verificação de identidade.", status_code=502)

    return {"session_id": session_id, "verification_url": verification_url}


def verify_webhook_signature(raw_body: bytes, signature_header: str | None) -> bool:
    """Valida a assinatura HMAC-SHA256 enviada pela Didit no webhook."""
    settings = get_settings()
    secret = (settings.didit_webhook_secret or "").strip()
    if not secret or not signature_header:
        return False
    provided = signature_header.strip()
    if "=" in provided:
        provided = provided.split("=", 1)[-1].strip()
    expected = hmac.new(secret.encode("utf-8"), raw_body, hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected, provided.lower())


def kyc_commitment(session_id: str, user_id: str) -> str:
    """Gera prova criptográfica (hash) da verificação KYC sem armazenar CPF/RG no banco."""
    settings = get_settings()
    raw = f"ttp-kyc:{settings.jwt_secret_key}:{user_id}:{session_id}".encode("utf-8")
    return "kyc:" + hashlib.sha256(raw).hexdigest()
