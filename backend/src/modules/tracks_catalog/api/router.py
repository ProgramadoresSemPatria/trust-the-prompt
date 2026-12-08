from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from src.modules.tracks_catalog.api.schemas import (
    CompetencyResponse,
    RubricResponse,
    ScoringPolicyResponse,
    TrackDetailResponse,
    TrackSummaryResponse,
)
from src.modules.tracks_catalog.domain.models import Track
from src.platform.database.session import get_db

router = APIRouter(prefix="/tracks", tags=["Trilhas Profissionais"])


@router.get("", response_model=list[TrackSummaryResponse])
def list_tracks(db: Session = Depends(get_db)) -> list[TrackSummaryResponse]:
    tracks = db.scalars(select(Track).where(Track.is_active.is_(True)).order_by(Track.slug)).all()
    return [TrackSummaryResponse.model_validate(track) for track in tracks]


SLUG_ALIAS = {"ai-engineer": "ai"}


@router.get("/{track_slug}", response_model=TrackDetailResponse)
def get_track_detail(track_slug: str, db: Session = Depends(get_db)) -> TrackDetailResponse:
    slug = SLUG_ALIAS.get(track_slug.strip().lower(), track_slug.strip().lower())
    track = db.scalar(
        select(Track)
        .options(
            selectinload(Track.competencies),
            selectinload(Track.scoring_policies),
            selectinload(Track.rubrics),
        )
        .where(Track.slug == slug, Track.is_active.is_(True))
    )
    if not track:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Trilha profissional não encontrada.",
        )

    active_policy = next((p for p in track.scoring_policies if p.is_active), None)
    active_rubrics = [r for r in track.rubrics if r.is_active]

    return TrackDetailResponse(
        id=track.id,
        slug=track.slug,
        name=track.name,
        description=track.description,
        supported_languages=track.supported_languages,
        certificate_validity_days=track.certificate_validity_days,
        is_active=track.is_active,
        competencies=[CompetencyResponse.model_validate(c) for c in track.competencies],
        active_scoring_policy=(
            ScoringPolicyResponse.model_validate(active_policy) if active_policy else None
        ),
        active_rubrics=[RubricResponse.model_validate(r) for r in active_rubrics],
    )
