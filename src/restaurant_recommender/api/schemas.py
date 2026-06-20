"""Versioned HTTP schemas for the deterministic recommendation API."""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from restaurant_recommender.domain.models import ReasonCode

ResponseMode = Literal["exact", "relaxed", "suggestions", "no_match"]


class ApiError(BaseModel):
    """Stable public error object."""

    code: str
    message: str
    request_id: str
    details: dict[str, object] = Field(default_factory=dict)


class ErrorResponse(BaseModel):
    """Stable public error envelope."""

    error: ApiError


class HealthResponse(BaseModel):
    """Liveness/readiness response without local paths or secrets."""

    status: Literal["ok", "unready"]
    ready: bool
    request_id: str
    artifact_version: str | None = None
    artifact_schema_version: str | None = None
    scoring_version: str | None = None
    served_restaurants: int | None = None
    llm_available: bool = False


class CatalogMetadataResponse(BaseModel):
    """Public catalog metadata."""

    request_id: str
    artifact_version: str
    artifact_schema_version: str
    scoring_version: str
    alias_version: str
    served_restaurants: int
    mean_rating: float
    p95_votes: int
    llm_available: bool = False


class CatalogValuesResponse(BaseModel):
    """Ordered catalog vocabulary response."""

    request_id: str
    artifact_version: str
    values: list[str]


class MetricsResponse(BaseModel):
    """Coarse operational counters for local release probes."""

    request_count: int
    error_count: int
    recommendation_count: int
    response_modes: dict[str, int]
    llm_validation_statuses: dict[str, int]
    last_artifact_version: str | None = None
    last_scoring_version: str | None = None


class RecommendationRequestBody(BaseModel):
    """Public recommendation request body."""

    model_config = ConfigDict(extra="forbid")

    location: str = Field(min_length=1, max_length=120)
    cuisines: list[str] = Field(min_length=1, max_length=8)
    max_cost_for_two_inr: int = Field(ge=0, le=100_000)
    min_rating: float | None = Field(default=None, ge=0, le=5)
    online_order: bool | None = None
    book_table: bool | None = None
    restaurant_types: list[str] = Field(default_factory=list, max_length=5)
    free_text: str | None = Field(default=None, max_length=1000)
    result_count: int = Field(default=5, ge=1, le=20)
    allow_relaxation: bool = False


class NormalizedRequestResponse(BaseModel):
    """Canonical hard-filter summary."""

    location: str
    cuisines: list[str]
    max_cost_for_two_inr: int
    min_rating: float | None
    online_order: bool | None
    book_table: bool | None
    restaurant_types: list[str]


class RelaxationRecordResponse(BaseModel):
    """Applied or proposed relaxation record."""

    step: int
    constraint: str
    original_value: object
    proposed_value: object
    reason_code: str
    materiality: Literal["minor", "moderate", "major"]
    disclosure: str
    auto_apply: bool


class FilterStepResponse(BaseModel):
    """Candidate count after one filtering stage."""

    stage: str
    count: int


class RecommendationItemResponse(BaseModel):
    """Public recommendation item with no internal score terms."""

    restaurant_id: str
    rank: int
    name: str
    location: str
    cuisines: list[str]
    rating: float | None
    votes: int
    cost_for_two_inr: int | None
    reason_codes: list[ReasonCode]
    explanation: str
    trade_offs: list[str]


class RecommendationMetadataResponse(BaseModel):
    """Traceable recommendation metadata."""

    request_id: str
    artifact_version: str
    artifact_schema_version: str
    scoring_version: str
    explanation_mode: Literal["deterministic"] = "deterministic"
    exact_candidate_count: int
    relaxed_candidate_count: int
    bounded_candidate_count: int
    llm_available: bool = False
    llm_used: bool = False
    llm_provider: str | None = None
    llm_model: str | None = None
    prompt_version: str | None = None
    llm_latency_ms: float | None = None
    llm_validation_status: str | None = None
    llm_fallback_reason: str | None = None
    llm_token_usage: dict[str, int] = Field(default_factory=dict)


class RecommendationResponseBody(BaseModel):
    """Recommendation response with exact, relaxed, no-match, or suggestion mode."""

    status: ResponseMode
    original_request: NormalizedRequestResponse
    effective_request: NormalizedRequestResponse
    normalized_request: NormalizedRequestResponse
    recommendations: list[RecommendationItemResponse]
    filter_trace: list[FilterStepResponse]
    warnings: list[str]
    guidance: str | None = None
    applied_relaxations: list[RelaxationRecordResponse]
    unapplied_suggestions: list[RelaxationRecordResponse]
    relaxation_disclosures: list[str]
    metadata: RecommendationMetadataResponse
