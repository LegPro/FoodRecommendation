"""Typed staging, serving, and report models for the artifact pipeline."""

from collections.abc import Mapping
from dataclasses import dataclass
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


@dataclass(frozen=True, slots=True)
class StagedRestaurant:
    """One validated and normalized source row before deduplication."""

    source_row_number: int
    identity_key: str
    name: str
    normalized_name: str
    address: str | None
    normalized_address: str | None
    location: str
    normalized_location: str
    listing_area: str | None
    cuisines: tuple[str, ...]
    normalized_cuisines: tuple[str, ...]
    restaurant_types: tuple[str, ...]
    rating: float | None
    votes: int
    cost_for_two_inr: int | None
    online_order: bool | None
    book_table: bool | None
    popular_dishes: tuple[str, ...]
    source_url: str | None


class RestaurantRecord(BaseModel):
    """Serving record written to the versioned Parquet catalog."""

    model_config = ConfigDict(frozen=True)

    id: str
    name: str
    normalized_name: str
    address: str | None
    location: str
    normalized_location: str
    listing_area: str | None
    cuisines: tuple[str, ...]
    normalized_cuisines: tuple[str, ...]
    restaurant_types: tuple[str, ...]
    rating: float | None = Field(default=None, ge=0, le=5)
    votes: int = Field(ge=0)
    cost_for_two_inr: int | None = Field(default=None, ge=0)
    online_order: bool | None
    book_table: bool | None
    popular_dishes: tuple[str, ...]
    source_url: str | None
    source_row_count: int = Field(ge=1)
    conflict_fields: tuple[str, ...]


class RejectionReport(BaseModel):
    """Aggregate rejected-row details without source text."""

    total_rejected: int
    reasons: dict[str, int]
    sampled_row_numbers: dict[str, tuple[int, ...]]


class DuplicateExample(BaseModel):
    """Safe review example for one merged establishment."""

    restaurant_id: str
    name: str
    location: str
    source_row_count: int
    conflict_fields: tuple[str, ...]


class DeduplicationReport(BaseModel):
    """Aggregate deduplication and conflict evidence."""

    identity_groups: int
    duplicate_groups: int
    rows_in_duplicate_groups: int
    maximum_group_size: int
    group_size_histogram: dict[str, int]
    conflict_counts: dict[str, int]
    largest_groups: tuple[DuplicateExample, ...]


class ArtifactQualityReport(BaseModel):
    """Quality results for the normalized serving records."""

    passed: bool
    served_rows: int
    unique_ids: int
    missing_counts: dict[str, int]
    invalid_counts: dict[str, int]
    warnings: tuple[str, ...]


class ArtifactManifest(BaseModel):
    """Reproducible metadata for one immutable catalog artifact."""

    manifest_version: str = "1.0"
    artifact_schema_version: str
    artifact_version: str
    artifact_file: str
    artifact_sha256: str
    artifact_size_bytes: int
    built_at_utc: datetime
    build_duration_seconds: float = Field(ge=0)
    source_dataset_id: str
    source_revision: str
    source_sha256: str
    source_size_bytes: int
    normalization_version: str
    stable_id_version: str
    deduplication_version: str
    raw_rows: int
    rejected_rows: int
    staged_rows: int
    duplicate_groups: int
    served_restaurants: int
    source_quality_passed: bool
    source_quality_findings: tuple[Mapping[str, object], ...]
    parsing_metrics: dict[str, dict[str, object]]
    missing_value_metrics: dict[str, dict[str, object]]
    rejection_report_file: str
    deduplication_report_file: str
    quality_report_file: str


class ActiveArtifact(BaseModel):
    """Small pointer updated only after full artifact validation."""

    artifact_version: str
    artifact_file: str
    manifest_file: str
    activated_at_utc: datetime


class ArtifactValidation(BaseModel):
    """Result of loading and validating an artifact contract."""

    valid: bool
    artifact_version: str | None
    artifact_path: str
    manifest_path: str
    row_count: int | None
    errors: tuple[str, ...]


class BuildResult(BaseModel):
    """Published paths and metrics returned by a successful build."""

    artifact_version: str
    artifact_path: str
    manifest_path: str
    active_pointer_path: str
    rejection_report_path: str
    deduplication_report_path: str
    quality_report_path: str
    raw_rows: int
    rejected_rows: int
    served_restaurants: int
    artifact_sha256: str
    artifact_size_bytes: int
    build_duration_seconds: float = Field(ge=0)
