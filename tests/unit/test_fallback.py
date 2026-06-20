"""Tests for no-match fallback planning and relaxation policy."""

from typing import cast

from restaurant_recommender.application.fallback import (
    FallbackPolicy,
    apply_relaxation,
    plan_relaxations,
)
from restaurant_recommender.domain.models import RecommendationRequest, Resolution
from restaurant_recommender.domain.repository import RestaurantCatalog


class PlanningCatalog:
    """Minimal catalog implementation needed by fallback planning tests."""

    def resolve_cuisines(self, values: list[str]) -> list[Resolution]:
        return [
            Resolution(
                input_value=value,
                resolved=value.casefold() == "cafe",
                canonical_value="Cafe" if value.casefold() == "cafe" else None,
                normalized_value="cafe" if value.casefold() == "cafe" else None,
                matched_by="exact" if value.casefold() == "cafe" else "unknown",
            )
            for value in values
        ]


def test_fallback_order_bounds_and_original_request_immutability() -> None:
    request = RecommendationRequest(
        location="Indiranagar",
        cuisines=("Italian",),
        max_cost_for_two_inr=1000,
        min_rating=5.0,
        online_order=True,
        book_table=True,
        restaurant_types=("Fine Dining",),
    )
    original = request.model_dump(mode="json")
    policy = FallbackPolicy(
        version="test",
        min_rating_floor=4.0,
        rating_step=0.5,
        budget_increment_inr=250,
        max_budget_for_two_inr=1500,
        cuisine_broadenings={"italian": "Cafe"},
    )

    proposals = plan_relaxations(
        request,
        catalog=cast(RestaurantCatalog, PlanningCatalog()),
        policy=policy,
    )

    assert request.model_dump(mode="json") == original
    assert [proposal.constraint for proposal in proposals] == [
        "online_order",
        "book_table",
        "restaurant_types",
        "min_rating",
        "min_rating",
        "cuisines",
        "max_cost_for_two_inr",
        "max_cost_for_two_inr",
    ]
    min_rating_values = [
        proposal.proposed_value for proposal in proposals if proposal.constraint == "min_rating"
    ]
    assert min_rating_values == [
        4.5,
        4.0,
    ]
    assert proposals[-1].proposed_value == 1500

    effective = request
    for proposal in proposals:
        effective = apply_relaxation(effective, proposal)

    assert effective.online_order is None
    assert effective.book_table is None
    assert effective.restaurant_types == ()
    assert effective.min_rating == 4.0
    assert effective.cuisines == ("Italian", "Cafe")
    assert effective.max_cost_for_two_inr == 1500
