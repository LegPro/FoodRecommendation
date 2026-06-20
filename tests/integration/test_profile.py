"""Integration tests for sanitized dataset profiling."""

import csv
import hashlib
from pathlib import Path

import pytest

from restaurant_recommender.ingestion.profile import profile_dataset
from restaurant_recommender.ingestion.source import DatasetSource

FIXTURE = Path(__file__).parents[1] / "fixtures" / "zomato_sample.csv"


def fixture_source() -> DatasetSource:
    payload = FIXTURE.read_bytes()
    with FIXTURE.open(encoding="utf-8", newline="") as source_file:
        header = next(csv.reader(source_file))
    return DatasetSource(
        dataset_id="test/zomato",
        revision="a" * 40,
        filename=FIXTURE.name,
        download_url="https://example.test/zomato.csv",
        size_bytes=len(payload),
        sha256=hashlib.sha256(payload).hexdigest(),
        upstream_dataset="test/upstream",
        upstream_version="1",
        data_as_of="2019-03-15",
        expected_columns=tuple(header),
    )


def test_profile_is_complete_and_does_not_expose_sensitive_content() -> None:
    profile = profile_dataset(FIXTURE, fixture_source())
    rendered = profile.model_dump_json()

    assert profile.rows == 4
    assert profile.columns == 17
    assert profile.parsed_fields["rating"].invalid_count == 1
    assert profile.parsed_fields["cost"].invalid_examples == ("800-1000",)
    assert profile.parsed_fields["online_order"].invalid_examples == ("Maybe",)
    assert profile.duplicate_profile.canonical_url_duplicate_groups == 1
    assert profile.duplicate_profile.names_spanning_multiple_locations == 1
    assert profile.sensitive_fields_profiled_as_content == ()
    assert "private text" not in rendered
    assert "secret review" not in rendered
    assert "1111111111" not in rendered


def test_profile_rejects_missing_schema_and_empty_data(tmp_path: Path) -> None:
    source = fixture_source().model_copy(
        update={"expected_columns": (*fixture_source().expected_columns, "missing_column")}
    )
    with pytest.raises(ValueError, match="missing expected columns"):
        profile_dataset(FIXTURE, source)

    empty = tmp_path / "empty.csv"
    empty.write_text(",".join(fixture_source().expected_columns) + "\n", encoding="utf-8")
    with pytest.raises(ValueError, match="zero rows"):
        profile_dataset(empty, fixture_source())
