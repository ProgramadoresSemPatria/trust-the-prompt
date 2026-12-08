"""Trilha cacheada, progresso, checkpoint 70% e revisão espaçada."""

from __future__ import annotations

from datetime import timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload
from sqlalchemy.orm.attributes import flag_modified

from src.modules.assessments.domain.models import Assessment
from src.modules.identity_auth.application.plans import has_study_path
from src.modules.identity_auth.domain.models import User
from src.modules.study_path.application.builder import build_payload, try_llm_payload, validate_payload
from src.modules.study_path.application.catalog import items_by_theme
from src.modules.study_path.domain.models import (
    CatalogGap,
    ContentItem,
    StudyReview,
    StudyStepProgress,
    StudyTrail,
    StudyTrailVersion,
)
from src.platform.database.base import utc_now

REVIEW_DAYS = (1, 3, 7, 14)


class StudyError(Exception):
    def __init__(self, message: str, status_code: int = 400, code: str = "study_error"):
        super().__init__(message)
        self.message = message
        self.status_code = status_code
        self.code = code


def access_state(db: Session, user: User) -> dict:
    if not has_study_path(user):
        return {"state": "paywall", "plan": getattr(user, "plan", "free") or "free"}
    exam = latest_exam(db, user.id)
    if not exam:
        return {"state": "need_exam", "plan": "member"}
    trail = current_trail(db, user.id)
    return {
        "state": "ready",
        "plan": "member",
        "has_trail": bool(trail),
        "assessment_id": exam.id,
    }


def latest_exam(db: Session, user_id: str) -> Assessment | None:
    return db.scalar(
        select(Assessment)
        .where(
            Assessment.user_id == user_id,
            Assessment.status == "completed",
            Assessment.final_score.is_not(None),
        )
        .order_by(Assessment.finished_at.desc())
    )


def current_trail(db: Session, user_id: str) -> StudyTrail | None:
    return db.scalar(
        select(StudyTrail)
        .options(selectinload(StudyTrail.steps), selectinload(StudyTrail.reviews))
        .where(StudyTrail.user_id == user_id)
        .order_by(StudyTrail.updated_at.desc())
    )


def _areas(exam: Assessment) -> list[dict]:
    body = exam.competency_scores or {}
    areas = body.get("areas") if isinstance(body, dict) else None
    return [item for item in areas or [] if isinstance(item, dict)]


def generate_trail(db: Session, user: User, weekly_hours: int | None = None, use_llm: bool = True) -> StudyTrail:
    if not has_study_path(user):
        raise StudyError("A trilha de estudos é do plano Membro.", 403, "member_required")
    exam = latest_exam(db, user.id)
    if not exam:
        raise StudyError("Termine uma avaliação para montar a trilha.", 409, "need_exam")
    areas = _areas(exam)
    if not areas:
        raise StudyError("A nota da prova ainda não tem temas. Gere o resultado de novo.", 409, "need_score")

    hours = weekly_hours
    trail = current_trail(db, user.id)
    if hours is None:
        hours = trail.weekly_hours if trail else 5

    catalog = items_by_theme(db)
    payload = build_payload(areas, catalog, hours, timed=True, low_confidence=[])
    if use_llm:
        refined = try_llm_payload(areas, catalog, hours)
        if refined:
            merged = dict(payload)
            if refined.get("message"):
                merged["message"] = refined["message"]
            payload = validate_payload(merged, catalog)
    payload = validate_payload(payload, catalog)

    if trail:
        db.add(
            StudyTrailVersion(
                trail_id=trail.id,
                version=trail.version,
                assessment_id=trail.assessment_id,
                payload=trail.payload,
            )
        )
        trail.version += 1
        trail.assessment_id = exam.id
        trail.weekly_hours = payload["weekly_hours"]
        trail.payload = payload
        flag_modified(trail, "payload")
        for row in list(trail.steps):
            db.delete(row)
        db.add(trail)
    else:
        trail = StudyTrail(
            user_id=user.id,
            assessment_id=exam.id,
            weekly_hours=payload["weekly_hours"],
            payload=payload,
        )
        db.add(trail)
    for gap in payload.get("gaps") or []:
        db.add(CatalogGap(theme=gap.get("theme") or "", note=gap.get("note") or "", trail_id=None))
    db.commit()
    db.refresh(trail)
    return trail


def ensure_trail(db: Session, user: User) -> StudyTrail:
    exam = latest_exam(db, user.id)
    trail = current_trail(db, user.id)
    if trail and exam and trail.assessment_id == exam.id:
        return trail
    return generate_trail(db, user, use_llm=False)


def _merge(trail: StudyTrail) -> dict:
    progress = {row.step_id: row for row in trail.steps}
    payload = dict(trail.payload or {})
    modules = []
    done = 0
    total = 0
    next_step = None
    learn_open = True
    for module in payload.get("modules") or []:
        steps = []
        module_done = True
        checkpoint_ok = module.get("kind") != "learn"
        seq_ready = True
        for step in module.get("steps") or []:
            row = progress.get(step["id"])
            status = row.status if row else step.get("status") or "todo"
            score = row.score if row else None
            item = dict(step)
            item["status"] = status
            item["score"] = score
            item["attempts"] = row.attempts if row else 0
            extra = item.get("type") == "reinforce"
            if module.get("kind") == "learn" and not learn_open:
                item["locked"] = True
            elif module.get("kind") == "learn" and not seq_ready and not extra:
                item["locked"] = True
            else:
                item["locked"] = False
            if status != "done":
                module_done = False
                if not extra:
                    seq_ready = False
                if next_step is None and not item["locked"]:
                    next_step = {**item, "theme": module.get("theme"), "module_id": module.get("id")}
            else:
                done += 1
                if item.get("type") == "checkpoint" and (score or 0) >= 70:
                    checkpoint_ok = True
            total += 1
            steps.append(item)
        status = "done" if module_done and (checkpoint_ok or module.get("kind") == "review") else "open"
        if module.get("kind") == "learn" and not learn_open:
            status = "locked"
        if module.get("kind") == "learn":
            learn_open = checkpoint_ok
        modules.append({**module, "steps": steps, "status": status})
    payload["modules"] = modules
    payload["weekly_hours"] = trail.weekly_hours
    payload["progress"] = round(100 * done / total) if total else 0
    payload["next"] = next_step
    payload["version"] = trail.version
    payload["trail_id"] = trail.id
    return payload


def public_trail(db: Session, user: User) -> dict:
    if not has_study_path(user):
        raise StudyError("A trilha de estudos é do plano Membro.", 403, "member_required")
    trail = ensure_trail(db, user)
    body = _merge(trail)
    today = [
        {
            "id": row.id,
            "resource_slug": row.resource_slug,
            "interval_day": row.interval_day,
            "due_at": row.due_at.isoformat() if row.due_at else None,
        }
        for row in trail.reviews
        if row.done_at is None and row.due_at <= utc_now()
    ]
    body["reviews"] = today
    return body


def set_hours(db: Session, user: User, hours: int) -> dict:
    trail = ensure_trail(db, user)
    trail.weekly_hours = max(2, min(int(hours), 20))
    payload = dict(trail.payload or {})
    total = int(payload.get("total_min") or 0)
    import math

    payload["weekly_hours"] = trail.weekly_hours
    payload["weeks"] = max(1, math.ceil(total / max(trail.weekly_hours * 60, 60)))
    trail.payload = payload
    flag_modified(trail, "payload")
    db.add(trail)
    db.commit()
    return public_trail(db, user)


def _progress(db: Session, trail: StudyTrail, step_id: str) -> StudyStepProgress:
    row = next((item for item in trail.steps if item.step_id == step_id), None)
    if row:
        return row
    row = StudyStepProgress(trail_id=trail.id, step_id=step_id, status="todo")
    db.add(row)
    trail.steps.append(row)
    return row


def _find_step(payload: dict, step_id: str) -> tuple[dict, dict] | None:
    for module in payload.get("modules") or []:
        for step in module.get("steps") or []:
            if step.get("id") == step_id:
                return module, step
    return None


def complete_step(db: Session, user: User, step_id: str) -> dict:
    if not has_study_path(user):
        raise StudyError("A trilha de estudos é do plano Membro.", 403, "member_required")
    trail = ensure_trail(db, user)
    found = _find_step(trail.payload or {}, step_id)
    if not found:
        raise StudyError("Etapa não encontrada.")
    module, step = found
    merged = _merge(trail)
    current = None
    for item in merged["modules"]:
        for row in item["steps"]:
            if row["id"] == step_id:
                current = row
    if current and current.get("locked"):
        raise StudyError("Essa etapa ainda está bloqueada.")
    if step.get("type") == "checkpoint":
        raise StudyError("Checkpoint se entrega com as respostas.")
    row = _progress(db, trail, step_id)
    row.status = "done"
    row.completed_at = utc_now()
    db.add(row)
    if step.get("type") == "flashcards":
        _schedule_reviews(db, trail, step.get("resource_slug") or "")
    db.commit()
    return public_trail(db, user)


def _schedule_reviews(db: Session, trail: StudyTrail, slug: str) -> None:
    if not slug:
        return
    now = utc_now()
    for day in REVIEW_DAYS:
        db.add(
            StudyReview(
                trail_id=trail.id,
                resource_slug=slug,
                interval_day=day,
                due_at=now + timedelta(days=day),
            )
        )


def grade_checkpoint(db: Session, user: User, step_id: str, answers: list[int]) -> dict:
    if not has_study_path(user):
        raise StudyError("A trilha de estudos é do plano Membro.", 403, "member_required")
    trail = ensure_trail(db, user)
    found = _find_step(trail.payload or {}, step_id)
    if not found:
        raise StudyError("Checkpoint não encontrado.")
    _module, step = found
    merged = _merge(trail)
    current = next(
        (row for item in merged["modules"] for row in item["steps"] if row["id"] == step_id),
        None,
    )
    if current and current.get("locked"):
        raise StudyError("Essa etapa ainda está bloqueada.")
    item = db.scalar(select(ContentItem).where(ContentItem.slug == step.get("resource_slug")))
    questions = ((item.extra or {}) if item else {}).get("questions") or []
    if not questions:
        raise StudyError("Este checkpoint não tem perguntas no catálogo.")
    hits = 0
    for index, question in enumerate(questions):
        choice = answers[index] if index < len(answers) else -1
        if choice == int(question.get("answer") or 0):
            hits += 1
    score = round(100 * hits / len(questions))
    row = _progress(db, trail, step_id)
    row.attempts = int(row.attempts or 0) + 1
    row.score = score
    if score >= 70:
        row.status = "done"
        row.completed_at = utc_now()
    else:
        row.status = "todo"
        _ensure_reinforce(db, trail, _module)
    db.add(row)
    db.commit()
    body = public_trail(db, user)
    body["checkpoint"] = {"score": score, "passed": score >= 70, "attempts": row.attempts}
    return body


def _ensure_reinforce(db: Session, trail: StudyTrail, module: dict) -> None:
    payload = dict(trail.payload or {})
    modules = []
    for item in payload.get("modules") or []:
        if item.get("id") != module.get("id"):
            modules.append(item)
            continue
        steps = list(item.get("steps") or [])
        if any(step.get("type") == "reinforce" for step in steps):
            modules.append(item)
            continue
        theme = item.get("theme")
        resource = db.scalar(
            select(ContentItem).where(ContentItem.theme == theme, ContentItem.kind == "reinforce")
        )
        if resource:
            steps.insert(
                -1 if steps and steps[-1].get("type") == "checkpoint" else len(steps),
                {
                    "id": f"{theme}:reinforce",
                    "type": "reinforce",
                    "title": resource.title,
                    "resource_slug": resource.slug,
                    "duration_min": resource.duration_min,
                    "locked": False,
                    "status": "todo",
                },
            )
        item = dict(item)
        item["steps"] = steps
        modules.append(item)
    payload["modules"] = modules
    trail.payload = payload
    flag_modified(trail, "payload")
    db.add(trail)


def finish_review(db: Session, user: User, review_id: str) -> dict:
    if not has_study_path(user):
        raise StudyError("A trilha de estudos é do plano Membro.", 403, "member_required")
    trail = ensure_trail(db, user)
    row = next((item for item in trail.reviews if item.id == review_id), None)
    if not row:
        raise StudyError("Revisão não encontrada.")
    row.done_at = utc_now()
    db.add(row)
    db.commit()
    return public_trail(db, user)


def resource_of(db: Session, user: User, slug: str) -> dict:
    if not has_study_path(user):
        raise StudyError("A trilha de estudos é do plano Membro.", 403, "member_required")
    item = db.scalar(select(ContentItem).where(ContentItem.slug == slug))
    if not item:
        raise StudyError("Material não encontrado.", 404)
    extra = dict(item.extra or {})
    if item.kind == "checkpoint":
        extra = {
            "questions": [
                {"prompt": q.get("prompt"), "choices": q.get("choices")} for q in extra.get("questions") or []
            ]
        }
    return {
        "slug": item.slug,
        "theme": item.theme,
        "kind": item.kind,
        "level": item.level,
        "title": item.title,
        "summary": item.summary,
        "body": item.body,
        "duration_min": item.duration_min,
        "extra": extra,
    }
