"""Alertas de certificados próximos da expiração (30 e 7 dias) + disparo opcional por e-mail.

Controlado por CERTIFICATE_NOTIFICATIONS_ENABLED no .env (desligável sem remover código).
"""

from datetime import datetime, timezone
import math

from sqlalchemy import select
from sqlalchemy.orm import Session

from src.config.settings import get_settings
from src.modules.assessments.domain.models import Assessment, Certificate
from src.modules.identity_auth.domain.models import User, UserStatus
from src.platform.notifications.email import send_email

EXPIRATION_MILESTONES_DAYS = (30, 7)

TRACK_LABELS = {
    "fullstack": "Full Stack",
    "data": "Data Engineer",
    "ai": "AI Engineer",
    "ai-engineer": "AI Engineer",
}


def _aware(stamp: datetime | None) -> datetime | None:
    if stamp is None:
        return None
    if stamp.tzinfo is None:
        return stamp.replace(tzinfo=timezone.utc)
    return stamp


def _track_label(track: str) -> str:
    return TRACK_LABELS.get((track or "").strip().lower(), track or "sua trilha")


def _pick_milestone(valid_until: datetime | None, now: datetime) -> tuple[int, int, datetime] | None:
    """Retorna (marco_dias, dias_restantes, expires_at) se o certificado vencer em até 30 dias."""
    expires_at = _aware(valid_until)
    if expires_at is None:
        return None
    remaining_seconds = (expires_at - now).total_seconds()
    if remaining_seconds <= 0:
        return None
    days_remaining = math.ceil(remaining_seconds / 86400)
    for milestone in sorted(EXPIRATION_MILESTONES_DAYS):
        if days_remaining <= milestone:
            return milestone, days_remaining, expires_at
    return None


def _build_copy(track: str, days_remaining: int, expires_at: datetime) -> tuple[str, str]:
    label = _track_label(track)
    unit = "dia" if days_remaining == 1 else "dias"
    date_br = expires_at.strftime("%d/%m/%Y")
    title = f"Seu certificado de {label} vence em {days_remaining} {unit}"
    message = (
        f"O seu certificado da trilha {label} expira em {date_br} ({days_remaining} {unit}). "
        "Faça uma nova avaliação antes do vencimento para manter sua certificação ativa."
    )
    return title, message


def expiring_certificates_for_user(db: Session, user_id: str, *, now: datetime | None = None) -> list[dict]:
    """Calcula em memória (somente leitura) os certificados do usuário que vencem em até 30 dias."""
    if not get_settings().certificate_notifications_enabled:
        return []
    reference = _aware(now) or datetime.now(timezone.utc)
    rows = db.execute(
        select(Certificate, Assessment)
        .join(Assessment, Assessment.id == Certificate.assessment_id)
        .where(Assessment.user_id == user_id, Certificate.valid_until.is_not(None))
    ).all()

    alerts: list[dict] = []
    for cert, attempt in rows:
        picked = _pick_milestone(cert.valid_until, reference)
        if not picked:
            continue
        milestone_days, days_remaining, expires_at = picked
        title, message = _build_copy(attempt.track, days_remaining, expires_at)
        alerts.append(
            {
                "certificate_id": cert.id,
                "track": attempt.track,
                "milestone_days": milestone_days,
                "days_remaining": days_remaining,
                "expires_at": expires_at,
                "title": title,
                "message": message,
            }
        )
    alerts.sort(key=lambda item: item["expires_at"])
    return alerts


def dispatch_expiration_emails(db: Session, *, now: datetime | None = None) -> int:
    """Envia e-mail (marcos de 30 e 7 dias) para certificados perto de vencer, sem repetir."""
    if not get_settings().certificate_notifications_enabled:
        return 0
    reference = _aware(now) or datetime.now(timezone.utc)
    rows = db.execute(
        select(Certificate, Assessment, User)
        .join(Assessment, Assessment.id == Certificate.assessment_id)
        .join(User, User.id == Assessment.user_id)
        .where(User.status == UserStatus.ACTIVE.value, Certificate.valid_until.is_not(None))
    ).all()

    sent = 0
    for cert, attempt, user in rows:
        picked = _pick_milestone(cert.valid_until, reference)
        if not picked:
            continue
        milestone_days, days_remaining, expires_at = picked
        field = "notified_7d_at" if milestone_days == 7 else "notified_30d_at"
        if getattr(cert, field) is not None:
            continue
        title, message = _build_copy(attempt.track, days_remaining, expires_at)
        if send_email(user.email, title, message):
            setattr(cert, field, reference)
            db.add(cert)
            db.commit()
            sent += 1
    return sent
