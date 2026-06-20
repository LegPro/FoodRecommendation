"""Integration tests for deterministic builds and atomic activation."""

import csv
import hashlib
import json
import shutil
from pathlib import Path
from typing import TypedDict

import polars as pl
import pytest

from restaurant_recommender.ingestion.artifact import load_active, load_manifest, validate_artifact
from restaurant_recommender.ingestion.build_artifact import build_catalog
from restaurant_recommender.ingestion.source import DatasetSource

ROOT = Path(__file__).parents[2]
FIXTURE = ROOT / "tests" / "fixtures" / "zomato_sample.csv"


class BuildInputs(TypedDict):
    source_config_path: Path
    source_path: Path
    quality_thresholds_path: Path
    artifact_schema_path: Path
    processed_dir: Path
    active_pointer: Path


def build_inputs(tmp_path: Path, *, minimum_rows: int = 1) -> BuildInputs:
    source_path = tmp_path / "raw" / "sample.csv"
    source_path.parent.mkdir(parents=True)
    shutil.copyfile(FIXTURE, source_path)
    payload = source_path.read_bytes()
    with source_path.open(encoding="utf-8", newline="") as source_file:
        columns = tuple(next(csv.reader(source_file)))
    source = DatasetSource(
        dataset_id="test/zomato",
        revision="a" * 40,
        filename=source_path.name,
        download_url="https://example.test/sample.csv",
        size_bytes=len(payload),
        sha256=hashlib.sha256(payload).hexdigest(),
        upstream_dataset="test/upstream",
        upstream_version="1",
        data_as_of="2019-03-15",
        expected_columns=columns,
    )
    source_config = tmp_path / "source.json"
    source_config.write_text(source.model_dump_json(), encoding="utf-8")
    thresholds = tmp_path / "thresholds.json"
    thresholds.write_text(
        json.dumps(
            {
                "version": "test",
                "minimum_rows": minimum_rows,
                "maximum_rows": 10,
                "required_columns": ["name", "location", "cuisines"],
                "maximum_missing_ratios": {"name": 0, "location": 1, "cuisines": 1},
                "maximum_invalid_ratios": {
                    "rating": 1,
                    "votes": 1,
                    "cost": 1,
                    "online_order": 1,
                    "book_table": 1,
                },
                "warning_duplicate_group_ratio": 1,
                "maximum_unique_growth_ratio": 1,
                "baseline_unique_counts": {},
            }
        ),
        encoding="utf-8",
    )
    return {
        "source_config_path": source_config,
        "source_path": source_path,
        "quality_thresholds_path": thresholds,
        "artifact_schema_path": ROOT / "config" / "artifact-schema.v1.json",
        "processed_dir": tmp_path / "processed",
        "active_pointer": tmp_path / "processed" / "active.json",
    }


def test_build_is_reproducible_and_valid(tmp_path: Path) -> None:
    inputs = build_inputs(tmp_path)

    first = build_catalog(**inputs)
    first_frame = pl.read_parquet(first.artifact_path)
    second = build_catalog(**inputs)
    second_frame = pl.read_parquet(second.artifact_path)

    assert first.artifact_version == second.artifact_version
    assert first.artifact_sha256 == second.artifact_sha256
    assert first.served_restaurants == 2
    assert first.rejected_rows == 1
    assert first_frame.equals(second_frame)
    assert first_frame.get_column("id").n_unique() == first_frame.height
    assert validate_artifact(Path(first.manifest_path)).valid is True
    manifest = load_manifest(Path(first.manifest_path))
    assert manifest.raw_rows == 4
    assert manifest.staged_rows == 3
    assert manifest.duplicate_groups == 1
    assert not {"phone", "reviews_list", "menu_item"}.intersection(first_frame.columns)


@pytest.mark.parametrize("stage", ["artifact", "reports", "manifest", "activate"])
def test_publish_failure_preserves_active_pointer(tmp_path: Path, stage: str) -> None:
    inputs = build_inputs(tmp_path)
    build_catalog(**inputs)
    pointer = inputs["active_pointer"]
    before = pointer.read_bytes()

    def fail_at(current: str) -> None:
        if current == stage:
            raise RuntimeError(f"injected failure at {stage}")

    with pytest.raises(RuntimeError, match="injected failure"):
        build_catalog(**inputs, before_publish=fail_at)

    assert pointer.read_bytes() == before
    assert load_active(pointer).artifact_version


def test_quality_failure_does_not_publish(tmp_path: Path) -> None:
    inputs = build_inputs(tmp_path, minimum_rows=9)

    with pytest.raises(ValueError, match="quality thresholds"):
        build_catalog(**inputs)

    assert not inputs["active_pointer"].exists()
