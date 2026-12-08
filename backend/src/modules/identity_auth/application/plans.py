"""Catálogo de planos, intervalo da prova e assinatura."""

from __future__ import annotations

from datetime import timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from src.modules.identity_auth.domain.models import Subscription, User
from src.platform.database.base import utc_now

FREE_WAIT_DAYS = 30
MEMBER_WAIT_DAYS = 10
PLAN_FREE = "free"
PLAN_MEMBER = "member"
INTERVALS = {"month", "year"}
METHODS = {
    "pix": {"id": "pix", "label": "Pix", "hint": "Confirma na hora, sem tarifa extra."},
    "credit": {"id": "credit", "label": "Cartão de crédito", "hint": "Visa, Mastercard, Elo e Amex."},
    "boleto": {"id": "boleto", "label": "Boleto", "hint": "Compensa em até 3 dias úteis."},
    "debit": {"id": "debit", "label": "Cartão de débito", "hint": "Débito à vista no banco."},
    "paypal": {"id": "paypal", "label": "PayPal", "hint": "Paga com saldo ou cartão no PayPal."},
}

CATALOG = {
    PLAN_FREE: {
        "id": PLAN_FREE,
        "name": "Free",
        "price_month": 0,
        "price_year": 0,
        "wait_days": FREE_WAIT_DAYS,
        "study_path": False,
        "features": [
            "Uma avaliação por trilha a cada 30 dias",
            "Certificado e ranking iguais aos do Membro",
            "Perfil público, foto e currículo",
            "Sem trilha de estudos depois da nota",
        ],
    },
    PLAN_MEMBER: {
        "id": PLAN_MEMBER,
        "name": "Membro",
        "price_month": 3000,
        "price_year": 28800,
        "wait_days": MEMBER_WAIT_DAYS,
        "study_path": True,
        "features": [
            "Uma avaliação por trilha a cada 10 dias",
            "Trilha de estudos depois da avaliação",
            "Certificado e ranking iguais aos do Free",
            "Perfil público, foto e currículo",
        ],
    },
}


class PlanError(Exception):
    def __init__(self, message: str, status_code: int = 400):
        super().__init__(message)
        self.message = message
        self.status_code = status_code


def normalize_plan(value: str | None) -> str:
    plan = (value or PLAN_FREE).strip().lower()
    return PLAN_MEMBER if plan == PLAN_MEMBER else PLAN_FREE


def wait_days_for(user: User | str | None) -> int:
    plan = user if isinstance(user, str) else getattr(user, "plan", None)
    return CATALOG[normalize_plan(plan)]["wait_days"]


def has_study_path(user: User | str | None) -> bool:
    plan = user if isinstance(user, str) else getattr(user, "plan", None)
    return bool(CATALOG[normalize_plan(plan)]["study_path"])


def catalog_payload() -> dict:
    return {
        "plans": list(CATALOG.values()),
        "methods": list(METHODS.values()),
        "intervals": [
            {
                "id": "month",
                "label": "Mensal",
                "hint": "R$ 30 por mês. Cobra todo mês.",
            },
            {
                "id": "year",
                "label": "Anual",
                "hint": "R$ 288 no ano. Sai R$ 24 por mês.",
            },
        ],
    }


def plan_view(user: User) -> dict:
    plan = normalize_plan(getattr(user, "plan", None))
    return {
        "plan": plan,
        "plan_label": CATALOG[plan]["name"],
        "plan_interval": getattr(user, "plan_interval", "") or "",
        "plan_renews_at": getattr(user, "plan_renews_at", None),
        "wait_days": wait_days_for(plan),
        "has_study_path": has_study_path(plan),
    }


def subscribe(db: Session, user: User, interval: str, method: str) -> Subscription:
    cycle = (interval or "").strip().lower()
    pay = (method or "").strip().lower()
    if cycle not in INTERVALS:
        raise PlanError("Escolha pagar no mês ou no ano.")
    if pay not in METHODS:
        raise PlanError("Escolha uma forma de pagamento.")

    amount = CATALOG[PLAN_MEMBER]["price_year" if cycle == "year" else "price_month"]
    days = 365 if cycle == "year" else 30
    renews = utc_now() + timedelta(days=days)

    active = db.scalars(
        select(Subscription).where(Subscription.user_id == user.id, Subscription.status == "active")
    ).all()
    for row in active:
        row.status = "replaced"
        db.add(row)

    item = Subscription(
        user_id=user.id,
        plan=PLAN_MEMBER,
        interval=cycle,
        method=pay,
        status="active",
        amount_cents=int(amount),
        renews_at=renews,
    )
    user.plan = PLAN_MEMBER
    user.plan_interval = cycle
    user.plan_renews_at = renews
    db.add(item)
    db.add(user)
    db.commit()
    db.refresh(user)
    db.refresh(item)
    return item


def cancel_member(db: Session, user: User) -> User:
    active = db.scalars(
        select(Subscription).where(Subscription.user_id == user.id, Subscription.status == "active")
    ).all()
    for row in active:
        row.status = "canceled"
        db.add(row)
    user.plan = PLAN_FREE
    user.plan_interval = ""
    user.plan_renews_at = None
    db.add(user)
    db.commit()
    db.refresh(user)
    return user
