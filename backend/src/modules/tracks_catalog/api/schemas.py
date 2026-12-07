from pydantic import BaseModel, ConfigDict


class CompetencyResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    code: str
    name: str
    category: str
    description: str
    is_core: bool


class ScoringPolicyResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    version: str
    stage_weights: dict[str, float]
    competency_weights: dict[str, float]
    seniority_thresholds: dict[str, float]
    min_competency_floors: dict[str, dict[str, float]]
    is_active: bool


class RubricResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    stage_type: str
    version: str
    title: str
    criteria: list[dict]
    is_active: bool


class TrackSummaryResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    slug: str
    name: str
    description: str
    supported_languages: list[str]
    certificate_validity_days: int
    is_active: bool


class TrackDetailResponse(TrackSummaryResponse):
    competencies: list[CompetencyResponse]
    active_scoring_policy: ScoringPolicyResponse | None
    active_rubrics: list[RubricResponse]
