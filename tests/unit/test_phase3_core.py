"""Tests for Phase 3 catalog, scoring, and deterministic recommendations."""

import json
from datetime import UTC, datetime
from pathlib import Path

import pytest

from restaurant_recommender.application.recommendation import RecommendationService
from restaurant_recommender.domain.models import (
    HardConstraints,
    RecommendationRequest,
    SoftPreferences,
)
from restaurant_recommender.domain.scoring import (
    ScoringConfig,
    load_scoring_config,
    rank_candidates,
    score_restaurant,
    soft_preference_tokens,
)
from restaurant_recommender.infrastructure.catalog import ParquetRestaurantCatalog
from restaurant_recommender.ingestion.artifact import write_json, write_parquet
from restaurant_recommender.ingestion.models import (
    ActiveArtifact,
    ArtifactManifest,
    RestaurantRecord,
)
from restaurant_recommender.ingestion.source import sha256_file


def record(
    identifier: str,
    *,
    name: str,
    location: str = "Indiranagar",
    cuisines: tuple[str, ...] = ("Italian",),
    rating: float | None = 4.5,
    votes: int = 100,
    cost: int | None = 1000,
    online_order: bool | None = True,
    book_table: bool | None = False,
    restaurant_types: tuple[str, ...] = ("Cafe",),
    dishes: tuple[str, ...] = ("Pasta",),
) -> RestaurantRecord:
    normalized_cuisines = tuple(value.casefold() for value in cuisines)
    return RestaurantRecord(
        id=identifier,
        name=name,
        normalized_name=name.casefold(),
        address=f"{identifier} Main Road",
        location=location,
        normalized_location=location.casefold(),
        listing_area=location,
        cuisines=cuisines,
        normalized_cuisines=normalized_cuisines,
        restaurant_types=restaurant_types,
        rating=rating,
        votes=votes,
        cost_for_two_inr=cost,
        online_order=online_order,
        book_table=book_table,
        popular_dishes=dishes,
        source_url=f"https://example.test/{identifier}",
        source_row_count=1,
        conflict_fields=(),
    )


def default_records() -> list[RestaurantRecord]:
    return [
        record("rst_alpha", name="Alpha", rating=4.5, votes=500, cost=1000),
        record("rst_beta", name="Beta", rating=4.9, votes=1, cost=900),
        record(
            "rst_gamma",
            name="Gamma",
            cuisines=("South Indian",),
            rating=None,
            votes=0,
            cost=300,
            online_order=None,
            restaurant_types=("Quick Bites",),
            dishes=(),
        ),
        record("rst_delta", name="Delta", rating=4.2, votes=100, cost=None),
        record(
            "rst_epsilon",
            name="Epsilon",
            location="Domlur",
            rating=4.8,
            votes=250,
            cost=800,
        ),
        record(
            "rst_zeta",
            name="Zeta",
            rating=4.2,
            votes=50,
            cost=1000,
            book_table=True,
            restaurant_types=("Casual Dining",),
        ),
    ]


def write_scoring(path: Path, *, candidate_bound: int = 20) -> Path:
    path.write_text(
        json.dumps(
            {
                "version": "test-score",
                "candidate_bound": candidate_bound,
                "prior_vote_count": 50,
                "weights": {
                    "confidence_adjusted_rating": 0.45,
                    "vote_confidence": 0.20,
                    "budget_fit": 0.15,
                    "cuisine_coverage": 0.15,
                    "soft_preference_match": 0.05,
                },
            }
        ),
        encoding="utf-8",
    )
    return path


def write_aliases(path: Path) -> Path:
    path.write_text(
        json.dumps(
            {
                "version": "test-aliases",
                "locations": {"indra": "Indiranagar"},
                "cuisines": {"italian food": "Italian"},
                "restaurant_types": {"dine out": "Casual Dining"},
            }
        ),
        encoding="utf-8",
    )
    return path


def write_active_catalog(
    tmp_path: Path,
    records: list[RestaurantRecord] | None = None,
) -> tuple[Path, Path, ParquetRestaurantCatalog, ScoringConfig]:
    source_records = records or default_records()
    processed = tmp_path / "processed"
    artifact = processed / "catalog-test.parquet"
    write_parquet(source_records, artifact)
    manifest = ArtifactManifest(
        artifact_schema_version="1.0",
        artifact_version="test",
        artifact_file=artifact.name,
        artifact_sha256=sha256_file(artifact),
        artifact_size_bytes=artifact.stat().st_size,
        built_at_utc=datetime.now(UTC),
        build_duration_seconds=0.1,
        source_dataset_id="test/source",
        source_revision="a" * 40,
        source_sha256="b" * 64,
        source_size_bytes=123,
        normalization_version="1.0",
        stable_id_version="1.0",
        deduplication_version="1.0",
        raw_rows=len(source_records),
        rejected_rows=0,
        staged_rows=len(source_records),
        duplicate_groups=0,
        served_restaurants=len(source_records),
        source_quality_passed=True,
        source_quality_findings=(),
        parsing_metrics={},
        missing_value_metrics={},
        rejection_report_file="rejections.json",
        deduplication_report_file="deduplication.json",
        quality_report_file="quality.json",
    )
    manifest_path = processed / "catalog-test.manifest.json"
    write_json(manifest, manifest_path)
    active = processed / "active.json"
    write_json(
        ActiveArtifact(
            artifact_version="test",
            artifact_file=artifact.name,
            manifest_file=manifest_path.name,
            activated_at_utc=datetime.now(UTC),
        ),
        active,
    )
    aliases = write_aliases(tmp_path / "aliases.json")
    scoring = load_scoring_config(write_scoring(tmp_path / "scoring.json"))
    return active, aliases, ParquetRestaurantCatalog.from_active_pointer(active, aliases), scoring


def test_catalog_contract_resolution_and_metadata(tmp_path: Path) -> None:
    _, _, catalog, _ = write_active_catalog(tmp_path)

    metadata = catalog.metadata()
    assert metadata.served_restaurants == 6
    assert metadata.artifact_version == "test"
    assert metadata.alias_version == "test-aliases"
    assert "Indiranagar" in catalog.locations()
    assert "Italian" in catalog.cuisines("Indiranagar")
    assert "Casual Dining" in catalog.restaurant_types()
    assert catalog.get("rst_alpha") is not None

    exact = catalog.resolve_location("  indiranagar ")
    alias = catalog.resolve_location("indra")
    unknown = catalog.resolve_location("Indra Nagarx")
    cuisine_alias = catalog.resolve_cuisines(["italian food"])[0]

    assert exact.resolved and exact.matched_by == "exact"
    assert alias.resolved and alias.matched_by == "alias"
    assert cuisine_alias.canonical_value == "Italian"
    assert not unknown.resolved
    assert "Indiranagar" in unknown.suggestions


def test_hard_filters_unknown_semantics_and_monotonicity(tmp_path: Path) -> None:
    _, _, catalog, _ = write_active_catalog(tmp_path)
    base = HardConstraints(
        location="Indiranagar",
        normalized_location="indiranagar",
        cuisines=("Italian",),
        normalized_cuisines=("italian",),
        max_cost_for_two_inr=1000,
        min_rating=4.0,
    )

    result = catalog.query(base)
    ids = {restaurant.id for restaurant in result.restaurants}
    assert ids == {"rst_alpha", "rst_beta", "rst_zeta"}
    assert "rst_delta" not in ids

    booked = catalog.query(base.model_copy(update={"book_table": True}))
    assert [restaurant.id for restaurant in booked.restaurants] == ["rst_zeta"]

    cheaper = catalog.query(base.model_copy(update={"max_cost_for_two_inr": 500}))
    stricter_rating = catalog.query(base.model_copy(update={"min_rating": 4.8}))
    assert len(cheaper.restaurants) <= len(result.restaurants)
    assert len(stricter_rating.restaurants) <= len(result.restaurants)

    multi_cuisine = catalog.query(
        base.model_copy(
            update={
                "cuisines": ("Italian", "South Indian"),
                "normalized_cuisines": ("italian", "south indian"),
                "min_rating": None,
            }
        )
    )
    assert {restaurant.id for restaurant in multi_cuisine.restaurants} >= {"rst_alpha", "rst_gamma"}


def test_scoring_math_and_stable_ordering(tmp_path: Path) -> None:
    _, _, catalog, scoring = write_active_catalog(tmp_path)
    constraints = HardConstraints(
        location="Indiranagar",
        normalized_location="indiranagar",
        cuisines=("Italian",),
        normalized_cuisines=("italian",),
        max_cost_for_two_inr=1000,
        min_rating=None,
    )
    restaurants = catalog.query(constraints).restaurants
    preferences = SoftPreferences(
        free_text="pasta cafe",
        tokens=soft_preference_tokens("pasta cafe"),
    )
    candidates = [
        score_restaurant(
            restaurant,
            constraints=constraints,
            preferences=preferences,
            config=scoring,
            catalog_mean_rating=catalog.metadata().mean_rating,
            p95_votes=catalog.metadata().p95_votes,
        )
        for restaurant in restaurants
    ]
    ranked = rank_candidates(candidates)

    assert ranked[0].restaurant.id == "rst_alpha"
    assert ranked[0].score_breakdown["cuisine_coverage"] == 1
    assert ranked[0].score_breakdown["soft_preference_match"] == 1
    assert "rst_delta" not in {candidate.restaurant.id for candidate in ranked}


def test_tied_scores_break_by_restaurant_id(tmp_path: Path) -> None:
    tied = [
        record("rst_b", name="Tie B", rating=4.0, votes=10, cost=500, dishes=()),
        record("rst_a", name="Tie A", rating=4.0, votes=10, cost=500, dishes=()),
    ]
    _, _, catalog, scoring = write_active_catalog(tmp_path, tied)
    request = RecommendationRequest(
        location="Indiranagar",
        cuisines=("Italian",),
        max_cost_for_two_inr=600,
        result_count=2,
    )

    response = RecommendationService(catalog=catalog, scoring=scoring).recommend(request)

    assert [item.restaurant_id for item in response.recommendations] == ["rst_a", "rst_b"]


def test_recommendation_service_bounds_explains_and_handles_no_match(tmp_path: Path) -> None:
    active, aliases, catalog, _ = write_active_catalog(tmp_path)
    scoring = load_scoring_config(write_scoring(tmp_path / "bounded.json", candidate_bound=1))
    service = RecommendationService(catalog=catalog, scoring=scoring)
    request = RecommendationRequest(
        location="indra",
        cuisines=("italian food",),
        max_cost_for_two_inr=1000,
        min_rating=4.0,
        online_order=True,
        free_text="pasta cafe",
        result_count=5,
    )

    first = service.recommend(request)
    second = RecommendationService(
        catalog=ParquetRestaurantCatalog.from_active_pointer(active, aliases),
        scoring=scoring,
    ).recommend(request)

    assert first.status == "ok"
    assert first.exact_candidate_count == 3
    assert first.bounded_candidate_count == 1
    assert len(first.recommendations) == 1
    assert first.recommendations[0].restaurant_id == second.recommendations[0].restaurant_id
    assert "INR" in first.recommendations[0].explanation
    assert "source_url" not in first.recommendations[0].evidence_fields
    assert first.metadata.artifact_version == "test"
    assert first.scoring.scoring_version == "test-score"

    no_match = service.recommend(
        RecommendationRequest(
            location="Indiranagar",
            cuisines=("Italian",),
            max_cost_for_two_inr=10,
        )
    )
    assert no_match.status == "no_match"
    assert no_match.no_match_reason == "NO_EXACT_MATCHES"
    assert not no_match.recommendations

    invalid = service.recommend(
        RecommendationRequest(
            location="Nowhere",
            cuisines=("Italian",),
            max_cost_for_two_inr=1000,
        )
    )
    assert invalid.status == "invalid_request"
    assert invalid.resolution_errors
    assert not invalid.recommendations


def test_request_validation_bounds() -> None:
    with pytest.raises(ValueError):
        RecommendationRequest(
            location="Indiranagar",
            cuisines=("Italian",),
            max_cost_for_two_inr=1000,
            min_rating=6,
        )
