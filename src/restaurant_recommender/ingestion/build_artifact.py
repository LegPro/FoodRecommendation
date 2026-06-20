"""End-to-end normalized catalog build and atomic publication."""

import json
import os
import tempfile
import time
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path

from restaurant_recommender.ingestion.artifact import (
    evaluate_artifact,
    load_manifest,
    validate_artifact,
    write_json,
    write_parquet,
)
from restaurant_recommender.ingestion.deduplicate import (
    DEDUPLICATION_VERSION,
    STABLE_ID_VERSION,
    deduplicate,
)
from restaurant_recommender.ingestion.models import (
    ActiveArtifact,
    ArtifactManifest,
    BuildResult,
)
from restaurant_recommender.ingestion.normalize import NORMALIZATION_VERSION, normalize_csv
from restaurant_recommender.ingestion.profile import profile_dataset
from restaurant_recommender.ingestion.quality import evaluate_profile, load_thresholds
from restaurant_recommender.ingestion.source import (
    DatasetSource,
    load_source,
    sha256_file,
    verify_source,
)

PublishCallback = Callable[[str], None]


def _schema_version(path: Path) -> str:
    payload = json.loads(path.read_text(encoding="utf-8"))
    version = payload.get("schema_version")
    if not isinstance(version, str):
        raise ValueError("artifact schema configuration lacks schema_version")
    return version


def _publish_file(source: Path, destination: Path) -> None:
    destination.parent.mkdir(parents=True, exist_ok=True)
    if destination.exists():
        if sha256_file(source) != sha256_file(destination):
            raise FileExistsError(
                f"immutable output already exists with different content: {destination}"
            )
        return
    os.replace(source, destination)


def _result(
    *,
    manifest: ArtifactManifest,
    processed_dir: Path,
    active_pointer: Path,
) -> BuildResult:
    return BuildResult(
        artifact_version=manifest.artifact_version,
        artifact_path=str(processed_dir / manifest.artifact_file),
        manifest_path=str(processed_dir / f"catalog-{manifest.artifact_version}.manifest.json"),
        active_pointer_path=str(active_pointer),
        rejection_report_path=str(processed_dir / manifest.rejection_report_file),
        deduplication_report_path=str(processed_dir / manifest.deduplication_report_file),
        quality_report_path=str(processed_dir / manifest.quality_report_file),
        raw_rows=manifest.raw_rows,
        rejected_rows=manifest.rejected_rows,
        served_restaurants=manifest.served_restaurants,
        artifact_sha256=manifest.artifact_sha256,
        artifact_size_bytes=manifest.artifact_size_bytes,
        build_duration_seconds=manifest.build_duration_seconds,
    )


def build_catalog(
    *,
    source_config_path: Path,
    source_path: Path,
    quality_thresholds_path: Path,
    artifact_schema_path: Path,
    processed_dir: Path,
    active_pointer: Path,
    before_publish: PublishCallback | None = None,
) -> BuildResult:
    """Build, validate, publish, and atomically activate one immutable catalog."""
    build_started = time.perf_counter()
    source: DatasetSource = load_source(source_config_path)
    source_verification = verify_source(source, source_path)
    if not source_verification.valid:
        raise ValueError("source file does not match the pinned size and checksum")

    source_profile = profile_dataset(source_path, source)
    source_quality = evaluate_profile(source_profile, load_thresholds(quality_thresholds_path))
    if not source_quality.passed:
        raise ValueError("source profile failed configured quality thresholds")

    staged, rejection_report, raw_rows = normalize_csv(source_path)
    records, deduplication_report = deduplicate(staged)
    artifact_quality = evaluate_artifact(records)
    if not artifact_quality.passed:
        raise ValueError("normalized artifact failed quality validation")

    processed_dir.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="catalog-build-", dir=processed_dir) as temporary_name:
        temporary_dir = Path(temporary_name)
        provisional_artifact = temporary_dir / "catalog.parquet"
        write_parquet(records, provisional_artifact)
        artifact_sha256 = sha256_file(provisional_artifact)
        artifact_version = artifact_sha256[:16]
        artifact_file = f"catalog-{artifact_version}.parquet"
        manifest_file = f"catalog-{artifact_version}.manifest.json"
        rejection_file = f"catalog-{artifact_version}.rejections.json"
        deduplication_file = f"catalog-{artifact_version}.deduplication.json"
        quality_file = f"catalog-{artifact_version}.quality.json"
        temporary_artifact = temporary_dir / artifact_file
        provisional_artifact.replace(temporary_artifact)

        write_json(rejection_report, temporary_dir / rejection_file)
        write_json(deduplication_report, temporary_dir / deduplication_file)
        write_json(artifact_quality, temporary_dir / quality_file)
        column_metrics: dict[str, dict[str, object]] = {
            column.name: {
                "missing_count": column.missing_count,
                "missing_ratio": column.missing_ratio,
                "unique_count": column.unique_count,
            }
            for column in source_profile.column_profiles
        }
        parsing_metrics: dict[str, dict[str, object]] = {
            name: metrics.model_dump(mode="json")
            for name, metrics in source_profile.parsed_fields.items()
        }
        manifest = ArtifactManifest(
            artifact_schema_version=_schema_version(artifact_schema_path),
            artifact_version=artifact_version,
            artifact_file=artifact_file,
            artifact_sha256=artifact_sha256,
            artifact_size_bytes=temporary_artifact.stat().st_size,
            built_at_utc=datetime.now(UTC),
            build_duration_seconds=time.perf_counter() - build_started,
            source_dataset_id=source.dataset_id,
            source_revision=source.revision,
            source_sha256=source.sha256,
            source_size_bytes=source.size_bytes,
            normalization_version=NORMALIZATION_VERSION,
            stable_id_version=STABLE_ID_VERSION,
            deduplication_version=DEDUPLICATION_VERSION,
            raw_rows=raw_rows,
            rejected_rows=rejection_report.total_rejected,
            staged_rows=len(staged),
            duplicate_groups=deduplication_report.duplicate_groups,
            served_restaurants=len(records),
            source_quality_passed=source_quality.passed,
            source_quality_findings=tuple(
                finding.model_dump(mode="json") for finding in source_quality.findings
            ),
            parsing_metrics=parsing_metrics,
            missing_value_metrics=column_metrics,
            rejection_report_file=rejection_file,
            deduplication_report_file=deduplication_file,
            quality_report_file=quality_file,
        )
        temporary_manifest = temporary_dir / manifest_file
        write_json(manifest, temporary_manifest)
        validation = validate_artifact(temporary_manifest, temporary_artifact)
        if not validation.valid:
            details = "; ".join(validation.errors)
            raise ValueError(f"temporary artifact validation failed: {details}")

        callback = before_publish or (lambda stage: None)
        callback("artifact")
        _publish_file(temporary_artifact, processed_dir / artifact_file)
        callback("reports")
        _publish_file(temporary_dir / rejection_file, processed_dir / rejection_file)
        _publish_file(temporary_dir / deduplication_file, processed_dir / deduplication_file)
        _publish_file(temporary_dir / quality_file, processed_dir / quality_file)
        callback("manifest")
        final_manifest_path = processed_dir / manifest_file
        if final_manifest_path.exists():
            existing_manifest = load_manifest(final_manifest_path)
            if (
                existing_manifest.artifact_sha256 != manifest.artifact_sha256
                or existing_manifest.artifact_schema_version != manifest.artifact_schema_version
                or existing_manifest.source_sha256 != manifest.source_sha256
                or existing_manifest.normalization_version != manifest.normalization_version
                or existing_manifest.stable_id_version != manifest.stable_id_version
                or existing_manifest.deduplication_version != manifest.deduplication_version
            ):
                raise FileExistsError("existing immutable manifest is incompatible with rebuild")
            manifest = existing_manifest
        else:
            _publish_file(temporary_manifest, final_manifest_path)

        final_validation = validate_artifact(final_manifest_path)
        if not final_validation.valid:
            details = "; ".join(final_validation.errors)
            raise ValueError(f"published artifact validation failed: {details}")

        callback("activate")
        temporary_pointer = temporary_dir / "active.json"
        write_json(
            ActiveArtifact(
                artifact_version=artifact_version,
                artifact_file=artifact_file,
                manifest_file=manifest_file,
                activated_at_utc=datetime.now(UTC),
            ),
            temporary_pointer,
        )
        active_pointer.parent.mkdir(parents=True, exist_ok=True)
        os.replace(temporary_pointer, active_pointer)
        return _result(
            manifest=manifest, processed_dir=processed_dir, active_pointer=active_pointer
        )
