from datetime import datetime

from sqlalchemy import DateTime, Float, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from src.platform.database.base import JSONBType, Base, TimestampMixin, UUIDPrimaryKeyMixin, utc_now


class ContentItem(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "content_items"
    __table_args__ = (UniqueConstraint("slug", name="uq_content_item_slug"),)

    slug: Mapped[str] = mapped_column(String(80), nullable=False, index=True)
    theme: Mapped[str] = mapped_column(String(80), index=True, nullable=False)
    kind: Mapped[str] = mapped_column(String(32), nullable=False)
    level: Mapped[str] = mapped_column(String(24), default="basic", nullable=False)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    summary: Mapped[str] = mapped_column(Text, default="", nullable=False)
    body: Mapped[str] = mapped_column(Text, default="", nullable=False)
    duration_min: Mapped[int] = mapped_column(Integer, default=10, nullable=False)
    extra: Mapped[dict | None] = mapped_column(JSONBType, nullable=True)


class StudyTrail(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "study_trails"

    user_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("users.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    assessment_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("assessments.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    weekly_hours: Mapped[int] = mapped_column(Integer, default=5, nullable=False)
    payload: Mapped[dict] = mapped_column(JSONBType, nullable=False)

    steps: Mapped[list["StudyStepProgress"]] = relationship(
        back_populates="trail",
        cascade="all, delete-orphan",
    )
    reviews: Mapped[list["StudyReview"]] = relationship(
        back_populates="trail",
        cascade="all, delete-orphan",
    )


class StudyTrailVersion(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "study_trail_versions"

    trail_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("study_trails.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    version: Mapped[int] = mapped_column(Integer, nullable=False)
    assessment_id: Mapped[str] = mapped_column(String(36), nullable=False)
    payload: Mapped[dict] = mapped_column(JSONBType, nullable=False)


class StudyStepProgress(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "study_step_progress"
    __table_args__ = (UniqueConstraint("trail_id", "step_id", name="uq_study_step"),)

    trail_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("study_trails.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    step_id: Mapped[str] = mapped_column(String(80), nullable=False)
    status: Mapped[str] = mapped_column(String(24), default="todo", nullable=False)
    score: Mapped[float | None] = mapped_column(Float, nullable=True)
    attempts: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    trail: Mapped[StudyTrail] = relationship(back_populates="steps")


class StudyReview(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "study_reviews"

    trail_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("study_trails.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    resource_slug: Mapped[str] = mapped_column(String(80), nullable=False)
    due_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)
    interval_day: Mapped[int] = mapped_column(Integer, nullable=False)
    done_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    trail: Mapped[StudyTrail] = relationship(back_populates="reviews")


class CatalogGap(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "catalog_gaps"

    theme: Mapped[str] = mapped_column(String(80), nullable=False)
    note: Mapped[str] = mapped_column(Text, nullable=False)
    trail_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
