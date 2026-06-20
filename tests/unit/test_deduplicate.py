"""Tests for conservative duplicate merging and stable IDs."""

from dataclasses import replace

import pytest

from restaurant_recommender.ingestion.deduplicate import deduplicate, stable_restaurant_id
from restaurant_recommender.ingestion.models import StagedRestaurant


def staged(
    *,
    identity: str = "url|https://example.test/a|location|indiranagar",
    name: str = "Alpha",
    location: str = "Indiranagar",
    rating: float | None = 4.0,
    votes: int = 10,
    cost: int | None = 1000,
    cuisines: tuple[str, ...] = ("Italian",),
) -> StagedRestaurant:
    return StagedRestaurant(
        source_row_number=2,
        identity_key=identity,
        name=name,
        normalized_name=name.casefold(),
        address="1 Main Road",
        normalized_address="1 main road",
        location=location,
        normalized_location=location.casefold(),
        listing_area=location,
        cuisines=cuisines,
        normalized_cuisines=tuple(value.casefold() for value in cuisines),
        restaurant_types=("Cafe",),
        rating=rating,
        votes=votes,
        cost_for_two_inr=cost,
        online_order=True,
        book_table=False,
        popular_dishes=("Pasta",),
        source_url="https://example.test/a",
    )


def test_duplicate_merge_resolves_conflicts_deterministically() -> None:
    first = staged(rating=4.0, votes=10, cost=900)
    second = replace(
        first,
        source_row_number=3,
        rating=4.2,
        votes=20,
        cost_for_two_inr=1100,
        cuisines=("Italian", "Cafe"),
        normalized_cuisines=("italian", "cafe"),
    )

    records, report = deduplicate([second, first])

    assert len(records) == 1
    assert records[0].rating == 4.2
    assert records[0].votes == 20
    assert records[0].cost_for_two_inr == 900
    assert records[0].normalized_cuisines == ("cafe", "italian")
    assert {"rating", "votes", "cost_for_two_inr", "cuisines"} <= set(records[0].conflict_fields)
    assert report.duplicate_groups == 1


def test_chain_branches_and_shared_names_do_not_merge() -> None:
    first = staged()
    second = staged(
        identity="url|https://example.test/b|location|domlur",
        location="Domlur",
    )

    records, _ = deduplicate([first, second])

    assert len(records) == 2
    assert {record.normalized_location for record in records} == {"indiranagar", "domlur"}


def test_ids_and_content_are_stable_across_row_order() -> None:
    rows = [staged(), replace(staged(), source_row_number=3)]
    forward, _ = deduplicate(rows)
    reverse, _ = deduplicate(reversed(rows))

    assert [record.model_dump() for record in forward] == [
        record.model_dump() for record in reverse
    ]
    assert forward[0].id == stable_restaurant_id(rows[0].identity_key)
    assert "111" not in forward[0].id


def test_stable_id_collision_fails() -> None:
    rows = [
        staged(identity="first"),
        staged(identity="second", location="Domlur"),
    ]

    with pytest.raises(ValueError, match="collision"):
        deduplicate(rows, id_factory=lambda identity: "rst_collision")
