from enum import Enum

from sqlalchemy import Boolean, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from src.platform.database.base import Base, JSONBType, TimestampMixin, UUIDPrimaryKeyMixin


class StageType(str, Enum):
    QUIZ_MCQ = "QUIZ_MCQ"
    QUIZ_OPEN = "QUIZ_OPEN"
    DEBUGGING = "DEBUGGING"
    MINI_PROJECT = "MINI_PROJECT"


class Track(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "tracks"

    slug: Mapped[str] = mapped_column(String(64), unique=True, index=True, nullable=False)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    supported_languages: Mapped[list[str]] = mapped_column(JSONBType, default=list, nullable=False)
    certificate_validity_days: Mapped[int] = mapped_column(Integer, default=180, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    competencies: Mapped[list["Competency"]] = relationship(
        back_populates="track",
        cascade="all, delete-orphan",
        order_by="Competency.code",
    )
    scoring_policies: Mapped[list["TrackScoringPolicy"]] = relationship(
        back_populates="track",
        cascade="all, delete-orphan",
    )
    rubrics: Mapped[list["Rubric"]] = relationship(
        back_populates="track",
        cascade="all, delete-orphan",
    )


class Competency(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "competencies"
    __table_args__ = (UniqueConstraint("track_id", "code", name="uq_competency_track_code"),)

    track_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("tracks.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    code: Mapped[str] = mapped_column(String(64), nullable=False)
    name: Mapped[str] = mapped_column(String(140), nullable=False)
    category: Mapped[str] = mapped_column(String(64), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    is_core: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    track: Mapped[Track] = relationship(back_populates="competencies")


class TrackScoringPolicy(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "track_scoring_policies"
    __table_args__ = (UniqueConstraint("track_id", "version", name="uq_scoring_policy_track_version"),)

    track_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("tracks.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    version: Mapped[str] = mapped_column(String(32), nullable=False)
    stage_weights: Mapped[dict] = mapped_column(JSONBType, nullable=False)
    competency_weights: Mapped[dict] = mapped_column(JSONBType, nullable=False)
    seniority_thresholds: Mapped[dict] = mapped_column(JSONBType, nullable=False)
    min_competency_floors: Mapped[dict] = mapped_column(JSONBType, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    track: Mapped[Track] = relationship(back_populates="scoring_policies")


class Rubric(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "rubrics"
    __table_args__ = (
        UniqueConstraint("track_id", "stage_type", "version", name="uq_rubric_track_stage_version"),
    )

    track_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("tracks.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    stage_type: Mapped[str] = mapped_column(String(32), nullable=False)
    version: Mapped[str] = mapped_column(String(32), nullable=False)
    title: Mapped[str] = mapped_column(String(160), nullable=False)
    criteria: Mapped[list[dict]] = mapped_column(JSONBType, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    track: Mapped[Track] = relationship(back_populates="rubrics")
