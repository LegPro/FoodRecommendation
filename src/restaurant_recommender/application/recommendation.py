"""Deterministic recommendation orchestration."""

from restaurant_recommender.domain.models import (
    Candidate,
    HardConstraints,
    Recommendation,
    RecommendationRequest,
    RecommendationResponse,
    Resolution,
    SoftPreferences,
)
from restaurant_recommender.domain.repository import RestaurantCatalog
from restaurant_recommender.domain.scoring import (
    ScoringConfig,
    rank_candidates,
    score_restaurant,
    soft_preference_tokens,
)
from restaurant_recommender.ingestion.parsing import normalize_key

STATIC_DATASET_WARNING = (
    "Restaurant facts come from a static historical dataset and may no longer be current."
)


def _resolved_or_errors(resolutions: list[Resolution]) -> tuple[tuple[str, ...], tuple[str, ...]]:
    canonical = tuple(
        resolution.canonical_value for resolution in resolutions if resolution.resolved
    )
    normalized = tuple(
        resolution.normalized_value for resolution in resolutions if resolution.resolved
    )
    assert all(value is not None for value in canonical)
    assert all(value is not None for value in normalized)
    return canonical, normalized  # type: ignore[return-value]


def _reason_error(
    *,
    location: Resolution,
    cuisines: list[Resolution],
    restaurant_types: list[Resolution],
) -> str:
    if not location.resolved:
        return "UNKNOWN_LOCATION"
    if any(not resolution.resolved for resolution in cuisines):
        return "UNKNOWN_CUISINE"
    if any(not resolution.resolved for resolution in restaurant_types):
        return "UNKNOWN_RESTAURANT_TYPE"
    return "UNKNOWN_REQUEST"


def _evidence_fields(candidate: Candidate) -> tuple[str, ...]:
    fields = ["location", "cuisines", "cost_for_two_inr", "votes"]
    if candidate.restaurant.rating is not None:
        fields.append("rating")
    if candidate.restaurant.online_order is not None:
        fields.append("online_order")
    if candidate.restaurant.book_table is not None:
        fields.append("book_table")
    if candidate.matched_preferences:
        fields.extend(["restaurant_types", "popular_dishes"])
    return tuple(fields)


def _explain(candidate: Candidate, constraints: HardConstraints) -> tuple[str, tuple[str, ...]]:
    restaurant = candidate.restaurant
    matched_cuisines = tuple(
        display
        for display, key in zip(restaurant.cuisines, restaurant.normalized_cuisines, strict=False)
        if key in constraints.normalized_cuisines
    )
    cuisine_text = ", ".join(matched_cuisines or restaurant.cuisines)
    parts = [f"Matches {cuisine_text} in {restaurant.location}."]
    if restaurant.cost_for_two_inr is not None:
        parts.append(f"Recorded cost for two is INR {restaurant.cost_for_two_inr}.")
    if restaurant.rating is not None:
        parts.append(f"Rating is {restaurant.rating:.1f} from {restaurant.votes} votes.")
    else:
        parts.append(f"Rating is unknown; vote count is {restaurant.votes}.")
    if constraints.online_order is True:
        parts.append("Online ordering is recorded as available.")
    if constraints.book_table is True:
        parts.append("Table booking is recorded as available.")
    if candidate.matched_preferences:
        parts.append(
            "Soft preference evidence matched: " + ", ".join(candidate.matched_preferences) + "."
        )
    trade_offs = tuple(
        f"{field} is unknown in the source artifact" for field in candidate.missing_optional_data
    )
    return " ".join(parts), trade_offs


def recommendation_from_candidate(
    candidate: Candidate,
    rank: int,
    constraints: HardConstraints,
) -> Recommendation:
    """Render a scored candidate as a deterministic recommendation."""
    explanation, trade_offs = _explain(candidate, constraints)
    restaurant = candidate.restaurant
    return Recommendation(
        restaurant_id=restaurant.id,
        rank=rank,
        name=restaurant.name,
        location=restaurant.location,
        cuisines=restaurant.cuisines,
        rating=restaurant.rating,
        votes=restaurant.votes,
        cost_for_two_inr=restaurant.cost_for_two_inr,
        deterministic_score=candidate.deterministic_score,
        reason_codes=candidate.reason_codes,
        score_breakdown=candidate.score_breakdown,
        explanation=explanation,
        evidence_fields=_evidence_fields(candidate),
        trade_offs=trade_offs,
    )


class RecommendationService:
    """Application service for deterministic recommendations."""

    def __init__(self, *, catalog: RestaurantCatalog, scoring: ScoringConfig) -> None:
        self._catalog = catalog
        self._scoring = scoring

    def recommend(self, request: RecommendationRequest) -> RecommendationResponse:
        """Resolve, filter, score, and explain a request without an LLM."""
        location = self._catalog.resolve_location(request.location)
        cuisine_resolutions = self._catalog.resolve_cuisines(list(request.cuisines))
        type_resolutions = self._catalog.resolve_restaurant_types(list(request.restaurant_types))
        errors = tuple(
            resolution
            for resolution in (location, *cuisine_resolutions, *type_resolutions)
            if not resolution.resolved
        )
        if errors:
            return RecommendationResponse(
                status="invalid_request",
                request=request,
                resolved_constraints=None,
                resolution_errors=errors,
                exact_candidate_count=0,
                bounded_candidate_count=0,
                recommendations=(),
                filter_trace=(),
                metadata=self._catalog.metadata(),
                scoring=self._scoring.metadata(),
                no_match_reason=_reason_error(
                    location=location,
                    cuisines=cuisine_resolutions,
                    restaurant_types=type_resolutions,
                ),
                static_dataset_warning=STATIC_DATASET_WARNING,
            )

        cuisine_display, cuisine_keys = _resolved_or_errors(cuisine_resolutions)
        type_display, type_keys = _resolved_or_errors(type_resolutions)
        assert location.canonical_value is not None
        assert location.normalized_value is not None
        constraints = HardConstraints(
            location=location.canonical_value,
            normalized_location=location.normalized_value,
            cuisines=cuisine_display,
            normalized_cuisines=cuisine_keys,
            max_cost_for_two_inr=request.max_cost_for_two_inr,
            min_rating=request.min_rating,
            online_order=request.online_order,
            book_table=request.book_table,
            restaurant_types=type_display,
            normalized_restaurant_types=type_keys,
        )
        preferences = SoftPreferences(
            free_text=request.free_text,
            tokens=soft_preference_tokens(request.free_text),
        )
        query = self._catalog.query(constraints)
        metadata = self._catalog.metadata()
        scored = [
            score_restaurant(
                restaurant,
                constraints=constraints,
                preferences=preferences,
                config=self._scoring,
                catalog_mean_rating=metadata.mean_rating,
                p95_votes=metadata.p95_votes,
            )
            for restaurant in query.restaurants
        ]
        ranked = rank_candidates(scored)
        bounded = ranked[: self._scoring.candidate_bound]
        recommendations = tuple(
            recommendation_from_candidate(candidate, rank, constraints)
            for rank, candidate in enumerate(bounded[: request.result_count], start=1)
        )
        return RecommendationResponse(
            status="ok" if recommendations else "no_match",
            request=request,
            resolved_constraints=constraints,
            resolution_errors=(),
            exact_candidate_count=len(query.restaurants),
            bounded_candidate_count=len(bounded),
            recommendations=recommendations,
            filter_trace=query.trace,
            metadata=metadata,
            scoring=self._scoring.metadata(),
            no_match_reason=None if recommendations else "NO_EXACT_MATCHES",
            static_dataset_warning=STATIC_DATASET_WARNING,
        )


def normalized_request_summary(response: RecommendationResponse) -> dict[str, object]:
    """Return a concise CLI-friendly request summary."""
    constraints = response.resolved_constraints
    if constraints is None:
        return {
            "location": normalize_key(response.request.location),
            "cuisines": [normalize_key(value) for value in response.request.cuisines],
        }
    return {
        "location": constraints.normalized_location,
        "cuisines": list(constraints.normalized_cuisines),
        "max_cost_for_two_inr": constraints.max_cost_for_two_inr,
        "min_rating": constraints.min_rating,
        "online_order": constraints.online_order,
        "book_table": constraints.book_table,
        "restaurant_types": list(constraints.normalized_restaurant_types),
    }
