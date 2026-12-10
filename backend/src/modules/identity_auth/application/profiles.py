"""Cartão público, slug, arquivos e estatísticas das provas."""

from __future__ import annotations

import re
import unicodedata
from pathlib import Path
from typing import Literal

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, selectinload

from src.modules.assessments.application.certificates import certificate_status
from src.modules.assessments.domain.models import Assessment, Certificate
from src.modules.identity_auth.api.schemas import UpdateCardRequest
from src.modules.identity_auth.domain.models import Profile, User, UserStatus

UPLOADS = Path(__file__).resolve().parents[4] / "var" / "uploads"
SLUG_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
MAX_SLUG_LENGTH = 40
MAX_AVATAR = 2 * 1024 * 1024
MAX_CV = 5 * 1024 * 1024
AVATAR_TYPES = {".jpg": "image/jpeg", ".png": "image/png", ".webp": "image/webp"}


class ProfileDomainError(Exception):
    def __init__(self, message: str, status_code: int = 400):
        super().__init__(message)
        self.message = message
        self.status_code = status_code


def _fold(text: str) -> str:
    normalized = unicodedata.normalize("NFKD", text or "")
    ascii_text = normalized.encode("ascii", "ignore").decode("ascii")
    slug = re.sub(r"[^a-z0-9]+", "-", ascii_text.lower()).strip("-")
    return slug[:MAX_SLUG_LENGTH].rstrip("-") or "pessoa"


def make_slug(db: Session, name: str, ignore_id: str | None = None) -> str:
    base = _fold(name)
    slug = base
    index = 0
    while True:
        row = db.scalar(select(Profile).where(Profile.slug == slug))
        if not row or row.user_id == ignore_id:
            return slug
        index += 1
        suffix = f"-{index}"
        prefix = base[: MAX_SLUG_LENGTH - len(suffix)].rstrip("-") or "pessoa"
        slug = f"{prefix}{suffix}"


def ensure_profile(db: Session, user: User) -> Profile:
    if user.profile:
        return user.profile
    existing = db.scalar(select(Profile).where(Profile.user_id == user.id))
    if existing:
        user.profile = existing
        return existing
    card = Profile(user_id=user.id, slug=make_slug(db, user.full_name, user.id))
    db.add(card)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        existing = db.scalar(select(Profile).where(Profile.user_id == user.id))
        if not existing:
            raise
        user.profile = existing
        return existing
    db.refresh(card)
    user.profile = card
    return card


def user_stats(
    db: Session,
    user_id: str,
    hide_named_certs: bool = False,
    include_certificate_details: bool = False,
) -> dict:
    rows = db.scalars(
        select(Assessment).where(Assessment.user_id == user_id, Assessment.status == "completed")
    ).all()
    scores = [float(item.final_score) for item in rows if item.final_score is not None]
    certs = []
    if rows:
        found = {
            item.assessment_id: item
            for item in db.scalars(
                select(Certificate).where(Certificate.assessment_id.in_([row.id for row in rows]))
            ).all()
        }
        for row in rows:
            cert = found.get(row.id)
            if not cert:
                continue
            payload = cert.payload if isinstance(cert.payload, dict) else {}
            cert_name = str(payload.get("name") or "")
            if hide_named_certs and cert_name and cert_name != "Candidato":
                continue
            certificate_stat = {
                "id": cert.id,
                "track": row.track,
                "level": row.level,
                "score": float(row.final_score) if row.final_score is not None else None,
            }
            if include_certificate_details:
                expires_at = cert.valid_until or payload.get("valid_until")
                certificate_stat.update(
                    {
                        "issued_at": payload.get("issued_at"),
                        "valid_until": expires_at,
                        "status": certificate_status(expires_at),
                    }
                )
            certs.append(certificate_stat)
    return {
        "completed": len(scores),
        "average": round(sum(scores) / len(scores)) if scores else None,
        "highest": max(scores) if scores else None,
        "lowest": min(scores) if scores else None,
        "certificates": certs,
    }


def card_payload(card: Profile | None) -> dict:
    if not card:
        return {
            "slug": "",
            "headline": "",
            "github": "",
            "linkedin": "",
            "contact_email": "",
            "is_public": False,
            "show_contact": False,
            "has_avatar": False,
            "has_cv": False,
        }
    return {
        "slug": card.slug,
        "headline": card.headline or "",
        "github": card.github or "",
        "linkedin": card.linkedin or "",
        "contact_email": card.contact_email or "",
        "is_public": bool(card.is_public),
        "show_contact": bool(card.show_contact),
        "has_avatar": bool(card.avatar_path),
        "has_cv": bool(card.cv_path),
    }


def _consents(user: User) -> list[dict]:
    return [
        {
            "consent_type": item.consent_type,
            "policy_version": item.policy_version,
            "accepted_at": item.accepted_at,
            "revoked_at": item.revoked_at,
        }
        for item in (user.consents or [])
    ]


def to_me(db: Session, user: User) -> dict:
    from src.modules.assessments.application.notifications import expiring_certificates_for_user
    from src.modules.identity_auth.application.plans import plan_view

    card = ensure_profile(db, user)
    return {
        "id": user.id,
        "full_name": user.full_name,
        "email": user.email,
        "role": user.role,
        "status": user.status,
        "created_at": user.created_at,
        "joined_at": user.created_at,
        "consents": _consents(user),
        "card": card_payload(card),
        "stats": user_stats(db, user.id),
        **plan_view(user),
        "kyc_status": getattr(user, "kyc_status", "unverified") or "unverified",
        "kyc_verified": (getattr(user, "kyc_status", "unverified") or "unverified") == "verified",
        "expiring_certificates": expiring_certificates_for_user(db, user.id),
    }


RANK_TRACKS = {
    "fullstack": "fullstack",
    "ai": "ai-engineer",
    "ai-engineer": "ai-engineer",
    "data": "data",
}


def _band(score: float) -> str:
    if score <= 10:
        return "Iniciante"
    if score <= 55:
        return "Júnior"
    if score <= 85:
        return "Pleno"
    if score <= 95:
        return "Sênior"
    return "Tech lead"


def _initials(name: str) -> str:
    parts = [part for part in str(name or "").split() if part]
    if not parts:
        return "?"
    if len(parts) == 1:
        return parts[0][:1].upper()
    return f"{parts[0][0]}{parts[-1][0]}".upper()


def list_public_ranking(db: Session, track: str = "fullstack", limit: int = 100) -> dict:
    from src.modules.assessments.engine import catalog_slug, exam_slug
    from src.modules.identity_auth.application.service import public_name_allowed

    canonical = RANK_TRACKS.get((track or "fullstack").strip().lower(), "fullstack")
    aliases = {canonical, exam_slug(canonical), catalog_slug(canonical)}
    cap = max(1, min(int(limit or 100), 100))
    scored = (
        Assessment.status == "completed",
        Assessment.final_score.is_not(None),
        Assessment.track.in_(aliases),
    )
    totals = (
        select(
            Assessment.user_id.label("user_id"),
            func.max(Assessment.final_score).label("highest"),
            func.avg(Assessment.final_score).label("average"),
            func.count(Assessment.id).label("completed"),
        )
        .where(*scored)
        .group_by(Assessment.user_id)
        .subquery()
    )
    ranked = db.scalar(
        select(func.count())
        .select_from(totals)
        .join(Profile, Profile.user_id == totals.c.user_id)
        .join(User, User.id == Profile.user_id)
        .where(Profile.is_public.is_(True), User.status == UserStatus.ACTIVE.value)
    ) or 0
    completed = db.scalar(select(func.count()).select_from(Assessment).where(*scored)) or 0
    pending = (
        db.scalar(
            select(func.count())
            .select_from(Assessment)
            .where(Assessment.status == "in_progress", Assessment.track.in_(aliases))
        )
        or 0
    )
    rows = db.execute(
        select(Profile, totals.c.highest, totals.c.average, totals.c.completed)
        .join(User, User.id == Profile.user_id)
        .join(totals, totals.c.user_id == User.id)
        .where(Profile.is_public.is_(True), User.status == UserStatus.ACTIVE.value)
        .options(selectinload(Profile.user).selectinload(User.consents))
        .order_by(totals.c.highest.desc(), totals.c.completed.desc())
        .limit(cap)
    ).all()
    entries = []
    for card, highest, average, completed_n in rows:
        user = card.user
        if not user:
            continue
        score = float(highest or 0)
        name = user.full_name if public_name_allowed(user) else "Candidato"
        entries.append(
            {
                "slug": card.slug,
                "name": name,
                "headline": card.headline or "",
                "has_avatar": bool(card.avatar_path),
                "initials": _initials(name),
                "highest": round(score),
                "average": round(float(average)) if average is not None else None,
                "completed": int(completed_n or 0),
                "level": _band(score),
            }
        )
    return {
        "track": canonical,
        "ranked": int(ranked),
        "completed": int(completed),
        "pending": int(pending),
        "entries": entries,
    }


def load_public_profile(db: Session, slug: str) -> tuple[User, Profile] | None:
    card = db.scalar(
        select(Profile)
        .options(selectinload(Profile.user).selectinload(User.consents))
        .where(Profile.slug == slug, Profile.is_public.is_(True))
    )
    if not card or not card.user or card.user.status != UserStatus.ACTIVE.value:
        return None
    return card.user, card


def public_view(db: Session, user: User, card: Profile) -> dict:
    from src.modules.identity_auth.application.service import public_name_allowed

    named = public_name_allowed(user)
    stats = user_stats(db, user.id, hide_named_certs=not named, include_certificate_details=True)
    return {
        "slug": card.slug,
        "name": user.full_name if named else "Candidato",
        "headline": card.headline or "",
        "github": card.github or "",
        "linkedin": card.linkedin or "",
        "contact_email": card.contact_email if card.show_contact else "",
        "show_contact": bool(card.show_contact and card.contact_email),
        "has_avatar": bool(card.avatar_path),
        "has_cv": bool(card.cv_path),
        "joined_at": user.created_at,
        "stats": stats,
    }


def update_card(db: Session, user: User, payload: UpdateCardRequest) -> Profile:
    card = ensure_profile(db, user)
    taken = db.scalar(select(Profile).where(Profile.slug == payload.slug, Profile.user_id != user.id))
    if taken:
        raise ProfileDomainError("Este endereço já está em uso.", status_code=409)

    card.headline = payload.headline
    card.github = payload.github
    card.linkedin = payload.linkedin
    card.contact_email = payload.contact_email
    card.slug = payload.slug
    card.is_public = payload.is_public
    card.show_contact = payload.show_contact

    db.add(card)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise ProfileDomainError("Este endereço já está em uso.", status_code=409) from exc
    db.refresh(card)
    user.profile = card
    return card


def save_avatar(db: Session, user: User, data: bytes) -> Profile:
    suffix = sniff_image(data)
    if not suffix:
        raise ProfileDomainError("Envie uma foto jpg, png ou webp.", status_code=400)
    card = ensure_profile(db, user)
    card.avatar_path = save_named(user.id, "avatar", suffix, data)
    db.add(card)
    db.commit()
    db.refresh(card)
    user.profile = card
    return card


def save_cv(db: Session, user: User, data: bytes) -> Profile:
    if not sniff_pdf(data):
        raise ProfileDomainError("Envie o currículo em PDF.", status_code=400)
    card = ensure_profile(db, user)
    card.cv_path = save_named(user.id, "cv", ".pdf", data)
    db.add(card)
    db.commit()
    db.refresh(card)
    user.profile = card
    return card


def clear_upload(db: Session, user: User, field: Literal["avatar", "cv"]) -> Profile:
    card = ensure_profile(db, user)
    if field == "avatar":
        drop_named(card.avatar_path)
        card.avatar_path = ""
    else:
        drop_named(card.cv_path)
        card.cv_path = ""
    db.add(card)
    db.commit()
    db.refresh(card)
    user.profile = card
    return card


def user_dir(user_id: str) -> Path:
    folder = UPLOADS / user_id
    folder.mkdir(parents=True, exist_ok=True)
    return folder


def drop_named(relative: str) -> None:
    path = stored_file(relative)
    if path:
        path.unlink(missing_ok=True)


def stored_file(relative: str) -> Path | None:
    if not relative:
        return None
    try:
        resolved = (UPLOADS / relative).resolve()
        resolved.relative_to(UPLOADS.resolve())
    except (OSError, ValueError):
        return None
    if not resolved.is_file():
        return None
    return resolved


def sniff_image(data: bytes) -> str | None:
    if data[:3] == b"\xff\xd8\xff":
        return ".jpg"
    if data[:8] == b"\x89PNG\r\n\x1a\n":
        return ".png"
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return ".webp"
    return None


def sniff_pdf(data: bytes) -> bool:
    return data.startswith(b"%PDF")


def save_named(user_id: str, stem: str, suffix: str, data: bytes) -> str:
    folder = user_dir(user_id)
    path = folder / f"{stem}{suffix}"
    for old in folder.glob(f"{stem}.*"):
        if old != path:
            old.unlink(missing_ok=True)
    path.write_bytes(data)
    return f"{user_id}/{stem}{suffix}"
