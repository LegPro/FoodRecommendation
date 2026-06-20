"""Framework-independent recommendation domain models."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from restaurant_recommender.ingestion.parsing import normalize_text

ReasonCode = Literal[
    "LOCATION_MATCH",
    "CUISINE_MATCH",
    "WITHIN_BUDGET",
    "RATING_THRESHOLD_MET",
    "HIGH_VOTE_CONFIDENCE",
    "ONLINE_ORDER_AVAILABLE",
    "TABLE_BOOKING_AVAILABLE",
    "OPTIONAL_DATA_UNKNOWN",
    "SOFT_PREFERENCE_MATCH",
]


class Restaurant(BaseModel):
    """One restaurant from the validated serving catalog."""

    model_config = ConfigDict(frozen=True)

    id: str
    name: str
    normalized_name: str
    address: str | None
    location: str
    normalized_location: str
    listing_area: str | None
    cuisines: tuple[str, ...]
    normalized_cuisines: tuple[str, ...]
    restaurant_types: tuple[str, ...]
    rating: float | None = Field(default=None, ge=0, le=5)
    votes: int = Field(ge=0)
    cost_for_two_inr: int | None = Field(default=None, ge=0)
    online_order: bool | None
    book_table: bool | None
    popular_dishes: tuple[str, ...]
    source_url: str | None
    source_row_count: int = Field(ge=1)
    conflict_fields: tuple[str, ...]


class HardConstraints(BaseModel):
    """Resolved, canonical hard constraints used by the catalog."""

    model_config = ConfigDict(frozen=True)

    location: str
    normalized_location: str
    cuisines: tuple[str, ...]
    normalized_cuisines: tuple[str, ...]
    max_cost_for_two_inr: int = Field(ge=0)
    min_rating: float | None = Field(default=None, ge=0, le=5)
    online_order: bool | None = None
    book_table: bool | None = None
    restaurant_types: tuple[str, ...] = ()
    normalized_restaurant_types: tuple[str, ...] = ()


class SoftPreferences(BaseModel):
    """Hints that can affect score but never eligibility."""

    model_config = ConfigDict(frozen=True)

    free_text: str | None = Field(default=None, max_length=1000)
    tokens: tuple[str, ...] = ()


class RecommendationRequest(BaseModel):
    """Structured request accepted by the deterministic core."""

    model_config = ConfigDict(frozen=True)

    location: str = Field(min_length=1)
    cuisines: tuple[str, ...] = Field(min_length=1, max_length=8)
    max_cost_for_two_inr: int = Field(ge=0)
    min_rating: float | None = Field(default=None, ge=0, le=5)
    online_order: bool | None = None
    book_table: bool | None = None
    restaurant_types: tuple[str, ...] = Field(default=(), max_length=5)
    free_text: str | None = Field(default=None, max_length=1000)
    result_count: int = Field(default=5, ge=1, le=20)

    @field_validator("location", "free_text")
    @classmethod
    def clean_text(cls, value: str | None) -> str | None:
        """Normalize display text while preserving a missing optional value."""
        return normalize_text(value)

    @field_validator("cuisines", "restaurant_types")
    @classmethod
    def clean_tokens(cls, values: tuple[str, ...]) -> tuple[str, ...]:
        """Normalize requested token display values and reject empty entries."""
        cleaned = tuple(token for raw in values if (token := normalize_text(raw)) is not None)
        if not cleaned and values:
            raise ValueError("at least one non-empty value is required")
        return cleaned


class Resolution(BaseModel):
    """Vocabulary resolution outcome without silent substitution."""

    model_config = ConfigDict(frozen=True)

    input_value: str
    resolved: bool
    canonical_value: str | None
    normalized_value: str | None
    matched_by: Literal["exact", "alias", "unknown"]
    suggestions: tuple[str, ...] = ()


class CatalogMetadata(BaseModel):
    """Catalog readiness and ranking constants."""

    model_config = ConfigDict(frozen=True)

    artifact_version: str
    artifact_schema_version: str
    source_dataset_id: str
    served_restaurants: int
    loaded_at_utc: datetime
    load_duration_seconds: float = Field(ge=0)
    estimated_memory_bytes: int = Field(ge=0)
    mean_rating: float = Field(ge=0, le=5)
    p95_votes: int = Field(ge=0)
    alias_version: str


class FilterStep(BaseModel):
    """Candidate count after one hard-filter stage."""

    model_config = ConfigDict(frozen=True)

    stage: str
    count: int = Field(ge=0)


class CatalogQuery(BaseModel):
    """Catalog query result plus filter trace."""

    model_config = ConfigDict(frozen=True)

    restaurants: tuple[Restaurant, ...]
    trace: tuple[FilterStep, ...]


class ScoringMetadata(BaseModel):
    """Versioned score policy returned with recommendation output."""

    model_config = ConfigDict(frozen=True)

    scoring_version: str
    weights: dict[str, float]
    candidate_bound: int
    prior_vote_count: int


class Candidate(BaseModel):
    """A scored eligible restaurant."""

    model_config = ConfigDict(frozen=True)

    restaurant: Restaurant
    deterministic_score: float
    score_breakdown: dict[str, float]
    reason_codes: tuple[ReasonCode, ...]
    matched_preferences: tuple[str, ...]
    missing_optional_data: tuple[str, ...]


class Recommendation(BaseModel):
    """Rendered deterministic recommendation."""

    model_config = ConfigDict(frozen=True)

    restaurant_id: str
    rank: int
    name: str
    location: str
    cuisines: tuple[str, ...]
    rating: float | None
    votes: int
    cost_for_two_inr: int | None
    deterministic_score: float
    reason_codes: tuple[ReasonCode, ...]
    score_breakdown: dict[str, float]
    explanation: str
    evidence_fields: tuple[str, ...]
    trade_offs: tuple[str, ...]


class RecommendationResponse(BaseModel):
    """Complete deterministic response for CLI/API adapters."""

    model_config = ConfigDict(frozen=True)

    status: Literal["ok", "no_match", "invalid_request"]
    request: RecommendationRequest
    resolved_constraints: HardConstraints | None
    resolution_errors: tuple[Resolution, ...]
    exact_candidate_count: int
    bounded_candidate_count: int
    recommendations: tuple[Recommendation, ...]
    filter_trace: tuple[FilterStep, ...]
    metadata: CatalogMetadata
    scoring: ScoringMetadata
    no_match_reason: str | None = None
    static_dataset_warning: str
    relaxation_disclosures: tuple[str, ...] = ()
