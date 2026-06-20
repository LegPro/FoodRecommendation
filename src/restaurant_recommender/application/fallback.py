"""Explicit no-match fallback and relaxation planning."""

import json
from copy import deepcopy
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, Field

from restaurant_recommender.application.recommendation import RecommendationService
from restaurant_recommender.domain.models import RecommendationRequest, RecommendationResponse
from restaurant_recommender.domain.repository import RestaurantCatalog
from restaurant_recommender.domain.scoring import ScoringConfig
from restaurant_recommender.ingestion.parsing import normalize_key

ResponseMode = Literal["exact", "relaxed", "suggestions", "no_match", "invalid_request"]


class FallbackPolicy(BaseModel):
    """Versioned policy bounds for safe no-match handling."""

    version: str
    min_rating_floor: float = Field(ge=0, le=5)
    rating_step: float = Field(gt=0, le=5)
    budget_increment_inr: int = Field(gt=0)
    max_budget_for_two_inr: int = Field(gt=0)
    cuisine_broadenings: dict[str, str] = Field(default_factory=dict)


class RelaxationProposal(BaseModel):
    """One possible or applied request change."""

    step: int
    constraint: str
    original_value: object
    proposed_value: object
    reason_code: str
    materiality: Literal["minor", "moderate", "major"]
    disclosure: str
    auto_apply: bool


@dataclass(frozen=True, slots=True)
class FallbackOutcome:
    """Recommendation outcome with original/effective request traceability."""

    mode: ResponseMode
    original_request: RecommendationRequest
    effective_request: RecommendationRequest
    original_response: RecommendationResponse
    effective_response: RecommendationResponse
    applied_relaxations: tuple[RelaxationProposal, ...]
    unapplied_suggestions: tuple[RelaxationProposal, ...]


def load_fallback_policy(path: Path) -> FallbackPolicy:
    """Load versioned fallback policy."""
    return FallbackPolicy.model_validate_json(path.read_text(encoding="utf-8"))


def write_default_fallback_policy(path: Path) -> None:
    """Write a conservative default fallback policy."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(
            FallbackPolicy(
                version="1.0",
                min_rating_floor=3.0,
                rating_step=0.5,
                budget_increment_inr=250,
                max_budget_for_two_inr=2500,
            ).model_dump(mode="json"),
            indent=2,
            sort_keys=True,
        )
        + "\n",
        encoding="utf-8",
    )


def _with_step(proposal: RelaxationProposal, step: int) -> RelaxationProposal:
    return proposal.model_copy(update={"step": step})


def _next_proposal(
    request: RecommendationRequest,
    *,
    catalog: RestaurantCatalog,
    policy: FallbackPolicy,
) -> RelaxationProposal | None:
    if request.online_order is not None:
        return RelaxationProposal(
            step=0,
            constraint="online_order",
            original_value=request.online_order,
            proposed_value=None,
            reason_code="REMOVE_ONLINE_ORDER_REQUIREMENT",
            materiality="minor",
            disclosure="Removed the online-order requirement.",
            auto_apply=True,
        )
    if request.book_table is not None:
        return RelaxationProposal(
            step=0,
            constraint="book_table",
            original_value=request.book_table,
            proposed_value=None,
            reason_code="REMOVE_TABLE_BOOKING_REQUIREMENT",
            materiality="minor",
            disclosure="Removed the table-booking requirement.",
            auto_apply=True,
        )
    if request.restaurant_types:
        return RelaxationProposal(
            step=0,
            constraint="restaurant_types",
            original_value=list(request.restaurant_types),
            proposed_value=[],
            reason_code="REMOVE_RESTAURANT_TYPE_REQUIREMENT",
            materiality="minor",
            disclosure="Removed the restaurant-type requirement.",
            auto_apply=True,
        )
    if request.min_rating is not None and request.min_rating > policy.min_rating_floor:
        proposed = max(policy.min_rating_floor, request.min_rating - policy.rating_step)
        return RelaxationProposal(
            step=0,
            constraint="min_rating",
            original_value=request.min_rating,
            proposed_value=proposed,
            reason_code="LOWER_MIN_RATING",
            materiality="moderate",
            disclosure=f"Lowered minimum rating from {request.min_rating:g} to {proposed:g}.",
            auto_apply=True,
        )
    current_cuisine_keys = {normalize_key(value) for value in request.cuisines}
    for cuisine in request.cuisines:
        key = normalize_key(cuisine)
        broadened = policy.cuisine_broadenings.get(key or "")
        if broadened is None:
            continue
        broadened_resolution = catalog.resolve_cuisines([broadened])[0]
        if (
            broadened_resolution.resolved
            and broadened_resolution.canonical_value is not None
            and broadened_resolution.normalized_value not in current_cuisine_keys
        ):
            proposed_cuisines = [*request.cuisines, broadened_resolution.canonical_value]
            return RelaxationProposal(
                step=0,
                constraint="cuisines",
                original_value=list(request.cuisines),
                proposed_value=proposed_cuisines,
                reason_code="BROADEN_CUISINE",
                materiality="moderate",
                disclosure=(
                    f"Added related cuisine {broadened_resolution.canonical_value} "
                    "while keeping the original cuisine."
                ),
                auto_apply=True,
            )
    if request.max_cost_for_two_inr < policy.max_budget_for_two_inr:
        proposed_budget = min(
            policy.max_budget_for_two_inr,
            request.max_cost_for_two_inr + policy.budget_increment_inr,
        )
        return RelaxationProposal(
            step=0,
            constraint="max_cost_for_two_inr",
            original_value=request.max_cost_for_two_inr,
            proposed_value=proposed_budget,
            reason_code="INCREASE_BUDGET",
            materiality="major",
            disclosure=(
                f"Increased maximum cost for two from INR {request.max_cost_for_two_inr} "
                f"to INR {proposed_budget}."
            ),
            auto_apply=True,
        )
    return None


def apply_relaxation(
    request: RecommendationRequest,
    proposal: RelaxationProposal,
) -> RecommendationRequest:
    """Return a new request with one proposal applied."""
    update: dict[str, object] = {}
    if proposal.constraint == "online_order":
        update["online_order"] = None
    elif proposal.constraint == "book_table":
        update["book_table"] = None
    elif proposal.constraint == "restaurant_types":
        update["restaurant_types"] = ()
    elif proposal.constraint == "min_rating":
        update["min_rating"] = proposal.proposed_value
    elif proposal.constraint == "cuisines":
        proposed_cuisines = proposal.proposed_value
        assert isinstance(proposed_cuisines, list)
        update["cuisines"] = tuple(str(value) for value in proposed_cuisines)
    elif proposal.constraint == "max_cost_for_two_inr":
        update["max_cost_for_two_inr"] = proposal.proposed_value
    else:
        raise ValueError(f"unsupported relaxation constraint: {proposal.constraint}")
    return request.model_copy(update=update)


def plan_relaxations(
    request: RecommendationRequest,
    *,
    catalog: RestaurantCatalog,
    policy: FallbackPolicy,
) -> tuple[RelaxationProposal, ...]:
    """Plan the deterministic sequence of possible changes without mutating input."""
    planned: list[RelaxationProposal] = []
    current = request
    original_snapshot = request.model_dump(mode="json")
    for step in range(1, 25):
        proposal = _next_proposal(current, catalog=catalog, policy=policy)
        if proposal is None:
            break
        proposal = _with_step(proposal, step)
        planned.append(proposal)
        current = apply_relaxation(current, proposal)
    assert request.model_dump(mode="json") == original_snapshot
    return tuple(planned)


def recommend_with_fallback(
    request: RecommendationRequest,
    *,
    allow_relaxation: bool,
    catalog: RestaurantCatalog,
    scoring: ScoringConfig,
    policy: FallbackPolicy,
) -> FallbackOutcome:
    """Return exact, suggestions-only, relaxed, or no-match outcome."""
    original_request = request.model_copy(deep=True)
    service = RecommendationService(catalog=catalog, scoring=scoring)
    exact = service.recommend(request)
    if exact.status == "invalid_request":
        return FallbackOutcome(
            mode="invalid_request",
            original_request=original_request,
            effective_request=original_request,
            original_response=exact,
            effective_response=exact,
            applied_relaxations=(),
            unapplied_suggestions=(),
        )
    proposals = plan_relaxations(request, catalog=catalog, policy=policy)
    if exact.recommendations:
        return FallbackOutcome(
            mode="exact",
            original_request=original_request,
            effective_request=original_request,
            original_response=exact,
            effective_response=exact,
            applied_relaxations=(),
            unapplied_suggestions=(
                proposals if len(exact.recommendations) < request.result_count else ()
            ),
        )
    if not allow_relaxation:
        return FallbackOutcome(
            mode="suggestions" if proposals else "no_match",
            original_request=original_request,
            effective_request=original_request,
            original_response=exact,
            effective_response=exact,
            applied_relaxations=(),
            unapplied_suggestions=proposals,
        )

    current = request
    applied: list[RelaxationProposal] = []
    latest = exact
    for proposal in proposals:
        if not proposal.auto_apply:
            continue
        current = apply_relaxation(current, proposal)
        applied.append(proposal)
        latest = service.recommend(current)
        if latest.recommendations:
            return FallbackOutcome(
                mode="relaxed",
                original_request=original_request,
                effective_request=current,
                original_response=exact,
                effective_response=latest,
                applied_relaxations=tuple(applied),
                unapplied_suggestions=(),
            )

    return FallbackOutcome(
        mode="no_match",
        original_request=original_request,
        effective_request=deepcopy(current),
        original_response=exact,
        effective_response=latest,
        applied_relaxations=tuple(applied),
        unapplied_suggestions=(),
    )
