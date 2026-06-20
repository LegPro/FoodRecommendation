"""Deterministic scoring policy for eligible restaurants."""

import json
import math
from pathlib import Path

from pydantic import BaseModel, Field

from restaurant_recommender.domain.models import (
    Candidate,
    HardConstraints,
    Restaurant,
    ScoringMetadata,
    SoftPreferences,
)
from restaurant_recommender.ingestion.parsing import normalize_key


class ScoringWeights(BaseModel):
    """Score term weights loaded from versioned configuration."""

    confidence_adjusted_rating: float = Field(ge=0)
    vote_confidence: float = Field(ge=0)
    budget_fit: float = Field(ge=0)
    cuisine_coverage: float = Field(ge=0)
    soft_preference_match: float = Field(ge=0)


class ScoringConfig(BaseModel):
    """Versioned deterministic score configuration."""

    version: str
    candidate_bound: int = Field(ge=1, le=50)
    prior_vote_count: int = Field(ge=1)
    weights: ScoringWeights

    def metadata(self) -> ScoringMetadata:
        """Return a serializable metadata view."""
        return ScoringMetadata(
            scoring_version=self.version,
            weights=self.weights.model_dump(),
            candidate_bound=self.candidate_bound,
            prior_vote_count=self.prior_vote_count,
        )


def load_scoring_config(path: Path) -> ScoringConfig:
    """Load versioned score configuration."""
    return ScoringConfig.model_validate_json(path.read_text(encoding="utf-8"))


def write_default_scoring_config(path: Path) -> None:
    """Write a default score config for local experiments."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(
            {
                "version": "1.0",
                "candidate_bound": 20,
                "prior_vote_count": 50,
                "weights": ScoringWeights(
                    confidence_adjusted_rating=0.45,
                    vote_confidence=0.20,
                    budget_fit=0.15,
                    cuisine_coverage=0.15,
                    soft_preference_match=0.05,
                ).model_dump(),
            },
            indent=2,
            sort_keys=True,
        )
        + "\n",
        encoding="utf-8",
    )


def soft_preference_tokens(value: str | None) -> tuple[str, ...]:
    """Extract simple non-sensitive soft-preference tokens."""
    key = normalize_key(value)
    if key is None:
        return ()
    return tuple(token for token in key.split() if len(token) >= 3)


def _rating_term(
    restaurant: Restaurant, *, catalog_mean_rating: float, prior_vote_count: int
) -> float:
    rating = restaurant.rating if restaurant.rating is not None else catalog_mean_rating
    votes = restaurant.votes
    bayesian = (votes / (votes + prior_vote_count)) * rating + (
        prior_vote_count / (votes + prior_vote_count)
    ) * catalog_mean_rating
    return bayesian / 5


def _vote_term(votes: int, p95_votes: int) -> float:
    if p95_votes <= 0:
        return 0
    return min(math.log1p(votes) / math.log1p(p95_votes), 1.0)


def _budget_term(cost: int | None, max_cost: int) -> float:
    if cost is None:
        return 0
    if max_cost <= 0:
        return 1.0 if cost == 0 else 0
    slack_ratio = max((max_cost - cost) / max_cost, 0)
    return 1 - min(slack_ratio, 1) * 0.5


def _coverage_term(restaurant: Restaurant, constraints: HardConstraints) -> float:
    requested = set(constraints.normalized_cuisines)
    if not requested:
        return 0
    return len(requested.intersection(restaurant.normalized_cuisines)) / len(requested)


def _soft_term(
    restaurant: Restaurant,
    preferences: SoftPreferences,
) -> tuple[float, tuple[str, ...]]:
    if not preferences.tokens:
        return 0, ()
    evidence = " ".join(
        tuple(restaurant.restaurant_types)
        + tuple(restaurant.cuisines)
        + tuple(restaurant.popular_dishes)
    )
    evidence_key = normalize_key(evidence) or ""
    matched = tuple(token for token in preferences.tokens if token in evidence_key)
    return len(matched) / len(preferences.tokens), matched


def score_restaurant(
    restaurant: Restaurant,
    *,
    constraints: HardConstraints,
    preferences: SoftPreferences,
    config: ScoringConfig,
    catalog_mean_rating: float,
    p95_votes: int,
) -> Candidate:
    """Score one eligible restaurant and retain all terms."""
    rating = _rating_term(
        restaurant,
        catalog_mean_rating=catalog_mean_rating,
        prior_vote_count=config.prior_vote_count,
    )
    votes = _vote_term(restaurant.votes, p95_votes)
    budget = _budget_term(restaurant.cost_for_two_inr, constraints.max_cost_for_two_inr)
    coverage = _coverage_term(restaurant, constraints)
    soft, matched_preferences = _soft_term(restaurant, preferences)
    breakdown = {
        "confidence_adjusted_rating": rating,
        "vote_confidence": votes,
        "budget_fit": budget,
        "cuisine_coverage": coverage,
        "soft_preference_match": soft,
    }
    weights = config.weights
    total = (
        weights.confidence_adjusted_rating * rating
        + weights.vote_confidence * votes
        + weights.budget_fit * budget
        + weights.cuisine_coverage * coverage
        + weights.soft_preference_match * soft
    )
    missing = []
    if restaurant.rating is None:
        missing.append("rating")
    if restaurant.cost_for_two_inr is None:
        missing.append("cost_for_two_inr")
    if restaurant.online_order is None:
        missing.append("online_order")
    if restaurant.book_table is None:
        missing.append("book_table")
    reason_codes = ["LOCATION_MATCH", "CUISINE_MATCH", "WITHIN_BUDGET"]
    if constraints.min_rating is not None:
        reason_codes.append("RATING_THRESHOLD_MET")
    if votes >= 0.75:
        reason_codes.append("HIGH_VOTE_CONFIDENCE")
    if constraints.online_order is True:
        reason_codes.append("ONLINE_ORDER_AVAILABLE")
    if constraints.book_table is True:
        reason_codes.append("TABLE_BOOKING_AVAILABLE")
    if matched_preferences:
        reason_codes.append("SOFT_PREFERENCE_MATCH")
    if missing:
        reason_codes.append("OPTIONAL_DATA_UNKNOWN")
    return Candidate(
        restaurant=restaurant,
        deterministic_score=round(total, 10),
        score_breakdown={key: round(value, 10) for key, value in breakdown.items()},
        reason_codes=tuple(reason_codes),  # type: ignore[arg-type]
        matched_preferences=matched_preferences,
        missing_optional_data=tuple(missing),
    )


def rank_candidates(candidates: list[Candidate]) -> list[Candidate]:
    """Apply stable deterministic tie-breaking."""
    return sorted(
        candidates,
        key=lambda candidate: (
            -candidate.deterministic_score,
            -(candidate.score_breakdown["confidence_adjusted_rating"]),
            -candidate.restaurant.votes,
            candidate.restaurant.cost_for_two_inr
            if candidate.restaurant.cost_for_two_inr is not None
            else 10**9,
            candidate.restaurant.id,
        ),
    )
