"""Parquet artifact serialization, quality checks, and compatibility validation."""

import json
from collections import Counter
from pathlib import Path

import polars as pl
from polars._typing import PolarsDataType
from pydantic import BaseModel, ValidationError

from restaurant_recommender.ingestion.models import (
    ActiveArtifact,
    ArtifactManifest,
    ArtifactQualityReport,
    ArtifactValidation,
    RestaurantRecord,
)
from restaurant_recommender.ingestion.source import sha256_file

SUPPORTED_ARTIFACT_SCHEMA_VERSIONS = {"1.0"}
ARTIFACT_COLUMNS: tuple[str, ...] = (
    "id",
    "name",
    "normalized_name",
    "address",
    "location",
    "normalized_location",
    "listing_area",
    "cuisines",
    "normalized_cuisines",
    "restaurant_types",
    "rating",
    "votes",
    "cost_for_two_inr",
    "online_order",
    "book_table",
    "popular_dishes",
    "source_url",
    "source_row_count",
    "conflict_fields",
)
ARTIFACT_SCHEMA: dict[str, PolarsDataType] = {
    "id": pl.String,
    "name": pl.String,
    "normalized_name": pl.String,
    "address": pl.String,
    "location": pl.String,
    "normalized_location": pl.String,
    "listing_area": pl.String,
    "cuisines": pl.List(pl.String),
    "normalized_cuisines": pl.List(pl.String),
    "restaurant_types": pl.List(pl.String),
    "rating": pl.Float64,
    "votes": pl.Int64,
    "cost_for_two_inr": pl.Int64,
    "online_order": pl.Boolean,
    "book_table": pl.Boolean,
    "popular_dishes": pl.List(pl.String),
    "source_url": pl.String,
    "source_row_count": pl.Int64,
    "conflict_fields": pl.List(pl.String),
}
SENSITIVE_SOURCE_COLUMNS = {"phone", "reviews_list", "menu_item"}


def records_to_frame(records: list[RestaurantRecord]) -> pl.DataFrame:
    """Convert serving records to the exact version 1 Parquet schema."""
    rows = [record.model_dump(mode="python") for record in records]
    return pl.DataFrame(rows, schema=ARTIFACT_SCHEMA, strict=True).select(ARTIFACT_COLUMNS)


def write_parquet(records: list[RestaurantRecord], path: Path) -> None:
    """Write a deterministic, compressed serving artifact."""
    path.parent.mkdir(parents=True, exist_ok=True)
    records_to_frame(records).write_parquet(
        path,
        compression="zstd",
        compression_level=9,
        statistics=True,
    )


def evaluate_artifact(records: list[RestaurantRecord]) -> ArtifactQualityReport:
    """Evaluate normalized records before publication."""
    ids = [record.id for record in records]
    invalid = Counter[str]()
    for record in records:
        if not record.name or not record.normalized_name:
            invalid["name"] += 1
        if not record.location or not record.normalized_location:
            invalid["location"] += 1
        if not record.normalized_cuisines:
            invalid["cuisines"] += 1
        if record.rating is not None and not 0 <= record.rating <= 5:
            invalid["rating"] += 1
        if record.votes < 0:
            invalid["votes"] += 1
        if record.cost_for_two_inr is not None and record.cost_for_two_inr < 0:
            invalid["cost"] += 1
    if len(ids) != len(set(ids)):
        invalid["duplicate_ids"] += len(ids) - len(set(ids))
    missing = {
        "address": sum(record.address is None for record in records),
        "listing_area": sum(record.listing_area is None for record in records),
        "rating": sum(record.rating is None for record in records),
        "cost_for_two_inr": sum(record.cost_for_two_inr is None for record in records),
        "online_order": sum(record.online_order is None for record in records),
        "book_table": sum(record.book_table is None for record in records),
    }
    warnings = tuple(
        f"{field} is unknown for {count} served restaurants"
        for field, count in sorted(missing.items())
        if count
    )
    return ArtifactQualityReport(
        passed=bool(records) and not invalid,
        served_rows=len(records),
        unique_ids=len(set(ids)),
        missing_counts=missing,
        invalid_counts=dict(sorted(invalid.items())),
        warnings=warnings,
    )


def write_json(value: object, path: Path) -> None:
    """Write model or mapping data as stable UTF-8 JSON."""
    payload: object
    if isinstance(value, BaseModel):
        payload = value.model_dump(mode="json")
    else:
        payload = value
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def load_manifest(path: Path) -> ArtifactManifest:
    """Load a strict artifact manifest."""
    return ArtifactManifest.model_validate_json(path.read_text(encoding="utf-8"))


def load_active(path: Path) -> ActiveArtifact:
    """Load the active artifact pointer."""
    return ActiveArtifact.model_validate_json(path.read_text(encoding="utf-8"))


def validate_artifact(manifest_path: Path, artifact_path: Path | None = None) -> ArtifactValidation:
    """Validate manifest, checksum, schema, ranges, and stable-ID uniqueness."""
    errors: list[str] = []
    manifest: ArtifactManifest | None = None
    try:
        manifest = load_manifest(manifest_path)
    except (OSError, ValidationError, ValueError, json.JSONDecodeError) as error:
        errors.append(f"invalid manifest: {error}")
    resolved_artifact = artifact_path
    if manifest is not None and resolved_artifact is None:
        resolved_artifact = manifest_path.parent / manifest.artifact_file
    if resolved_artifact is None:
        resolved_artifact = manifest_path.parent / "unknown.parquet"

    row_count: int | None = None
    if manifest is not None:
        if manifest.artifact_schema_version not in SUPPORTED_ARTIFACT_SCHEMA_VERSIONS:
            errors.append(f"unsupported artifact schema: {manifest.artifact_schema_version}")
        if not resolved_artifact.exists():
            errors.append("artifact file is missing")
        else:
            actual_size = resolved_artifact.stat().st_size
            if actual_size != manifest.artifact_size_bytes:
                errors.append("artifact size does not match manifest")
            if sha256_file(resolved_artifact) != manifest.artifact_sha256:
                errors.append("artifact checksum does not match manifest")
            try:
                frame = pl.read_parquet(resolved_artifact)
                row_count = frame.height
                if tuple(frame.columns) != ARTIFACT_COLUMNS:
                    errors.append("artifact columns do not match schema version 1")
                for name, expected_type in ARTIFACT_SCHEMA.items():
                    if name in frame.schema and frame.schema[name] != expected_type:
                        errors.append(f"artifact type mismatch for {name}")
                if frame.height != manifest.served_restaurants:
                    errors.append("artifact row count does not match manifest")
                if frame.get_column("id").n_unique() != frame.height:
                    errors.append("artifact contains duplicate restaurant IDs")
                if (
                    frame.get_column("name").is_null().any()
                    or frame.get_column("location").is_null().any()
                ):
                    errors.append("artifact contains missing required identity fields")
                if frame.filter((pl.col("rating") < 0) | (pl.col("rating") > 5)).height:
                    errors.append("artifact contains invalid ratings")
                if frame.filter(pl.col("votes") < 0).height:
                    errors.append("artifact contains negative votes")
                if frame.filter(pl.col("cost_for_two_inr") < 0).height:
                    errors.append("artifact contains negative costs")
                if SENSITIVE_SOURCE_COLUMNS.intersection(frame.columns):
                    errors.append("artifact contains excluded sensitive source columns")
            except (OSError, pl.exceptions.PolarsError) as error:
                errors.append(f"artifact cannot be read: {error}")
    return ArtifactValidation(
        valid=not errors,
        artifact_version=manifest.artifact_version if manifest is not None else None,
        artifact_path=str(resolved_artifact),
        manifest_path=str(manifest_path),
        row_count=row_count,
        errors=tuple(errors),
    )


def inspect_restaurant(artifact_path: Path, restaurant_id: str) -> RestaurantRecord | None:
    """Return one serving record by stable ID."""
    frame = pl.scan_parquet(artifact_path).filter(pl.col("id") == restaurant_id).collect()
    if frame.is_empty():
        return None
    return RestaurantRecord.model_validate(frame.row(0, named=True))
