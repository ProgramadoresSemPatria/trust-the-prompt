from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from src.modules.identity_auth.api.dependencies import get_current_user
from src.modules.identity_auth.application.plans import has_study_path
from src.modules.identity_auth.domain.models import User
from src.modules.study_path.application.service import (
    StudyError,
    access_state,
    complete_step,
    finish_review,
    generate_trail,
    grade_checkpoint,
    public_trail,
    resource_of,
    set_hours,
)
from src.platform.database.session import get_db

router = APIRouter(prefix="/study-trail", tags=["Trilha de estudos"])


class HoursBody(BaseModel):
    hours: int = Field(ge=2, le=20)


class StepBody(BaseModel):
    step_id: str = Field(min_length=3, max_length=80)


class CheckpointBody(BaseModel):
    step_id: str = Field(min_length=3, max_length=80)
    answers: list[int] = Field(default_factory=list)


def _raise(exc: StudyError) -> None:
    raise HTTPException(status_code=exc.status_code, detail={"error": exc.message, "code": exc.code}) from exc


def require_member(user: User = Depends(get_current_user)) -> User:
    if not has_study_path(user):
        raise HTTPException(
            status_code=403,
            detail={"error": "A trilha de estudos é do plano Membro.", "code": "member_required"},
        )
    return user


@router.get("/status")
def get_status(user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> dict:
    return access_state(db, user)


@router.get("")
def get_trail(user: User = Depends(require_member), db: Session = Depends(get_db)) -> dict:
    try:
        return public_trail(db, user)
    except StudyError as exc:
        _raise(exc)
        raise


@router.post("/generate")
def post_generate(user: User = Depends(require_member), db: Session = Depends(get_db)) -> dict:
    try:
        generate_trail(db, user, use_llm=True)
        return public_trail(db, user)
    except StudyError as exc:
        _raise(exc)
        raise


@router.post("/hours")
def post_hours(payload: HoursBody, user: User = Depends(require_member), db: Session = Depends(get_db)) -> dict:
    try:
        return set_hours(db, user, payload.hours)
    except StudyError as exc:
        _raise(exc)
        raise


@router.post("/steps/complete")
def post_complete(payload: StepBody, user: User = Depends(require_member), db: Session = Depends(get_db)) -> dict:
    try:
        return complete_step(db, user, payload.step_id)
    except StudyError as exc:
        _raise(exc)
        raise


@router.post("/checkpoint")
def post_checkpoint(payload: CheckpointBody, user: User = Depends(require_member), db: Session = Depends(get_db)) -> dict:
    try:
        return grade_checkpoint(db, user, payload.step_id, payload.answers)
    except StudyError as exc:
        _raise(exc)
        raise


@router.post("/reviews/{review_id}")
def post_review(review_id: str, user: User = Depends(require_member), db: Session = Depends(get_db)) -> dict:
    try:
        return finish_review(db, user, review_id)
    except StudyError as exc:
        _raise(exc)
        raise


@router.get("/resources/{slug}")
def get_resource(slug: str, user: User = Depends(require_member), db: Session = Depends(get_db)) -> dict:
    try:
        return resource_of(db, user, slug)
    except StudyError as exc:
        _raise(exc)
        raise
