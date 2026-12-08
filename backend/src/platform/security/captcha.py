"""Validação de CAPTCHA no servidor (Cloudflare Turnstile ou provedor compatível)."""

import httpx

from src.config.settings import get_settings


class CaptchaError(Exception):
    """Erro lançado quando o CAPTCHA está ausente, é inválido ou o provedor não responde."""

    def __init__(self, message: str, status_code: int = 400):
        super().__init__(message)
        self.message = message
        self.status_code = status_code


def verify_captcha(token: str | None, client_ip: str | None = None) -> None:
    """Confirma com o provedor que o token do CAPTCHA é verdadeiro. Não faz nada se o CAPTCHA estiver desligado."""
    settings = get_settings()
    if not settings.captcha_enabled:
        return

    if not token or not token.strip():
        raise CaptchaError("Confirme que você não é um robô para criar a conta.", status_code=400)

    form = {"secret": settings.captcha_secret_key, "response": token.strip()}
    if client_ip:
        form["remoteip"] = client_ip

    try:
        response = httpx.post(
            settings.captcha_verify_url,
            data=form,
            timeout=settings.captcha_timeout_seconds,
        )
        response.raise_for_status()
        result = response.json()
    except (httpx.HTTPError, ValueError) as exc:
        raise CaptchaError(
            "Não foi possível validar o CAPTCHA agora. Tente de novo em instantes.",
            status_code=503,
        ) from exc

    if not isinstance(result, dict) or result.get("success") is not True:
        raise CaptchaError("CAPTCHA inválido ou expirado. Tente de novo.", status_code=400)
