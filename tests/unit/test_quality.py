"""Tests for versioned profile quality decisions."""

from pathlib import Path

from restaurant_recommender.ingestion.profile import (
    ColumnProfile,
    DatasetProfile,
    DuplicateProfile,
    ParsedFieldProfile,
    ProcessingMetrics,
)
from restaurant_recommender.ingestion.quality import (
    QualityThresholds,
    evaluate_profile,
    load_thresholds,
)


def minimal_profile(*, rows: int = 100, invalid_rating: float = 0.0) -> DatasetProfile:
    return DatasetProfile(
        dataset_id="owner/dataset",
        source_revision="a" * 40,
        source_sha256="b" * 64,
        rows=rows,
        columns=2,
        column_names=("name", "location"),
        schema_matches_expected=True,
        missing_expected_columns=(),
        unexpected_columns=(),
        column_profiles=(
            ColumnProfile(
                name="name",
                observed_dtype="String",
                missing_count=0,
                missing_ratio=0,
                unique_count=2,
            ),
            ColumnProfile(
                name="location",
                observed_dtype="String",
                missing_count=0,
                missing_ratio=0,
                unique_count=1,
            ),
        ),
        parsed_fields={
            "rating": ParsedFieldProfile(
                valid_count=rows,
                missing_count=0,
                invalid_count=int(rows * invalid_rating),
                invalid_ratio=invalid_rating,
                invalid_examples=(),
            )
        },
        unique_locations=1,
        unique_listing_areas=1,
        unique_cuisines=1,
        unique_restaurant_types=1,
        unique_restaurant_names=2,
        duplicate_profile=DuplicateProfile(
            exact_duplicate_rows=0,
            canonical_url_duplicate_groups=0,
            canonical_url_rows_in_groups=0,
            name_address_duplicate_groups=0,
            name_address_rows_in_groups=0,
            name_location_duplicate_groups=0,
            name_location_rows_in_groups=0,
            names_spanning_multiple_locations=0,
        ),
        text_sizes={},
        source_field_mapping=(),
        processing=ProcessingMetrics(
            library="polars",
            library_version="1",
            read_seconds=0.1,
            profile_seconds=0.1,
            dataframe_estimated_megabytes=1,
        ),
        warnings=(),
    )


def thresholds() -> QualityThresholds:
    return QualityThresholds(
        version="1",
        minimum_rows=90,
        maximum_rows=110,
        required_columns=("name", "location"),
        maximum_missing_ratios={"name": 0},
        maximum_invalid_ratios={"rating": 0.01},
        warning_duplicate_group_ratio=0.75,
        maximum_unique_growth_ratio=0.25,
        baseline_unique_counts={"locations": 1},
    )


def test_quality_profile_passes_and_fails_intentionally() -> None:
    assert evaluate_profile(minimal_profile(), thresholds()).passed is True

    result = evaluate_profile(minimal_profile(rows=120, invalid_rating=0.02), thresholds())
    assert result.passed is False
    assert {finding.code for finding in result.findings} == {
        "ROW_COUNT_OUT_OF_RANGE",
        "INVALID_RATIO_EXCEEDED",
    }


def test_load_thresholds(tmp_path: Path) -> None:
    path = tmp_path / "thresholds.json"
    path.write_text(thresholds().model_dump_json(), encoding="utf-8")
    assert load_thresholds(path).version == "1"
