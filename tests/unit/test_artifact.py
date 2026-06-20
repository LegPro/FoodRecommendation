"""Tests for Parquet serialization and artifact compatibility checks."""

from datetime import UTC, datetime
from pathlib import Path

import polars as pl

from restaurant_recommender.ingestion.artifact import (
    ARTIFACT_COLUMNS,
    evaluate_artifact,
    inspect_restaurant,
    validate_artifact,
    write_json,
    write_parquet,
)
from restaurant_recommender.ingestion.models import ArtifactManifest, RestaurantRecord
from restaurant_recommender.ingestion.source import sha256_file


def record(identifier: str = "rst_one") -> RestaurantRecord:
    return RestaurantRecord(
        id=identifier,
        name="Alpha",
        normalized_name="alpha",
        address="1 Main Road",
        location="Indiranagar",
        normalized_location="indiranagar",
        listing_area="Indiranagar",
        cuisines=("Italian",),
        normalized_cuisines=("italian",),
        restaurant_types=("Cafe",),
        rating=4.1,
        votes=100,
        cost_for_two_inr=1200,
        online_order=True,
        book_table=False,
        popular_dishes=("Pasta",),
        source_url="https://example.test/a",
        source_row_count=2,
        conflict_fields=(),
    )


def write_manifest(
    path: Path, artifact: Path, *, schema_version: str = "1.0", rows: int = 1
) -> None:
    write_json(
        ArtifactManifest(
            artifact_schema_version=schema_version,
            artifact_version="version",
            artifact_file=artifact.name,
            artifact_sha256=sha256_file(artifact),
            artifact_size_bytes=artifact.stat().st_size,
            built_at_utc=datetime.now(UTC),
            build_duration_seconds=1.25,
            source_dataset_id="test/source",
            source_revision="a" * 40,
            source_sha256="b" * 64,
            source_size_bytes=100,
            normalization_version="1.0",
            stable_id_version="1.0",
            deduplication_version="1.0",
            raw_rows=2,
            rejected_rows=0,
            staged_rows=2,
            duplicate_groups=1,
            served_restaurants=rows,
            source_quality_passed=True,
            source_quality_findings=(),
            parsing_metrics={},
            missing_value_metrics={},
            rejection_report_file="rejections.json",
            deduplication_report_file="deduplication.json",
            quality_report_file="quality.json",
        ),
        path,
    )


def test_write_validate_and_inspect_artifact(tmp_path: Path) -> None:
    artifact = tmp_path / "catalog.parquet"
    manifest = tmp_path / "catalog.manifest.json"
    write_parquet([record()], artifact)
    write_manifest(manifest, artifact)

    validation = validate_artifact(manifest)
    inspected = inspect_restaurant(artifact, "rst_one")

    assert validation.valid is True
    assert validation.row_count == 1
    assert inspected == record()
    assert tuple(pl.read_parquet(artifact).columns) == ARTIFACT_COLUMNS
    assert evaluate_artifact([record()]).passed is True


def test_checksum_and_schema_mismatch_are_rejected(tmp_path: Path) -> None:
    artifact = tmp_path / "catalog.parquet"
    manifest = tmp_path / "catalog.manifest.json"
    write_parquet([record()], artifact)
    write_manifest(manifest, artifact, schema_version="2.0")

    unsupported = validate_artifact(manifest)
    assert unsupported.valid is False
    assert any("unsupported" in error for error in unsupported.errors)

    write_manifest(manifest, artifact)
    artifact.write_bytes(artifact.read_bytes() + b"corruption")
    corrupt = validate_artifact(manifest)
    assert corrupt.valid is False
    assert any("checksum" in error or "size" in error for error in corrupt.errors)


def test_duplicate_ids_are_rejected(tmp_path: Path) -> None:
    artifact = tmp_path / "catalog.parquet"
    manifest = tmp_path / "catalog.manifest.json"
    write_parquet([record(), record()], artifact)
    write_manifest(manifest, artifact, rows=2)

    validation = validate_artifact(manifest)

    assert validation.valid is False
    assert "artifact contains duplicate restaurant IDs" in validation.errors


def test_invalid_manifest_and_missing_restaurant(tmp_path: Path) -> None:
    manifest = tmp_path / "invalid.json"
    manifest.write_text("{}", encoding="utf-8")
    validation = validate_artifact(manifest)
    assert validation.valid is False
    assert validation.artifact_version is None

    artifact = tmp_path / "catalog.parquet"
    write_parquet([record()], artifact)
    assert inspect_restaurant(artifact, "missing") is None
