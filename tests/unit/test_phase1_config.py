"""Contract tests for accepted Phase 1 configuration artifacts."""

import json
from pathlib import Path

from restaurant_recommender.ingestion.quality import load_thresholds
from restaurant_recommender.ingestion.source import load_source

ROOT = Path(__file__).parents[2]


def test_pinned_source_configuration() -> None:
    source = load_source(ROOT / "config" / "dataset-source.json")

    assert source.revision == "5738e9eda2fad49ad51c6e0ed26e761d9b947133"
    assert source.size_bytes == 574_072_999
    assert source.sha256 == "4b0c91c37585310d509873dc399fdf739c7d222fcf7a693e4461b23d25a9d43d"
    assert len(source.expected_columns) == 17


def test_artifact_schema_excludes_sensitive_and_large_text() -> None:
    schema = json.loads((ROOT / "config" / "artifact-schema.v1.json").read_text(encoding="utf-8"))
    fields = {field["name"] for field in schema["fields"]}

    assert schema["schema_version"] == "1.0"
    assert {"id", "name", "normalized_location", "normalized_cuisines"} <= fields
    assert set(schema["excluded_source_fields"]) == {"phone", "reviews_list", "menu_item"}


def test_quality_threshold_baselines_match_profile() -> None:
    thresholds = load_thresholds(ROOT / "config" / "quality-thresholds.v1.json")

    assert thresholds.minimum_rows <= 51_717 <= thresholds.maximum_rows
    assert thresholds.baseline_unique_counts == {
        "locations": 93,
        "cuisines": 107,
        "restaurant_types": 25,
    }
