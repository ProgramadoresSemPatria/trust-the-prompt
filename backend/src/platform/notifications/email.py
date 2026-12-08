"""Envio opcional de e-mails via SMTP usando apenas a biblioteca padrão do Python."""

from email.message import EmailMessage
import logging
import smtplib

from src.config.settings import get_settings

logger = logging.getLogger(__name__)


def send_email(to_email: str, subject: str, body: str) -> bool:
    """Envia e-mail se SMTP_ENABLED=true. Retorna True se enviado, False se desligado ou em caso de falha."""
    settings = get_settings()
    if not settings.smtp_enabled:
        return False

    message = EmailMessage()
    message["Subject"] = subject
    message["From"] = settings.smtp_from_email
    message["To"] = to_email
    message.set_content(body)

    try:
        with smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=settings.smtp_timeout_seconds) as client:
            if settings.smtp_use_tls:
                client.starttls()
            if settings.smtp_user:
                client.login(settings.smtp_user, settings.smtp_password)
            client.send_message(message)
        return True
    except (smtplib.SMTPException, OSError) as exc:
        logger.warning("Falha ao enviar e-mail de notificação para %s: %s", to_email, exc)
        return False

