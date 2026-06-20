"""Versioned Phase 1 quality thresholds and profile evaluation."""

from pathlib import Path

from pydantic import BaseModel, ConfigDict, Field

from restaurant_recommender.ingestion.profile import DatasetProfile


class QualityThresholds(BaseModel):
    """Configurable warning and failure boundaries for a source profile."""

    model_config = ConfigDict(frozen=True)

    version: str
    minimum_rows: int = Field(ge=1)
    maximum_rows: int = Field(ge=1)
    required_columns: tuple[str, ...]
    maximum_missing_ratios: dict[str, float]
    maximum_invalid_ratios: dict[str, float]
    warning_duplicate_group_ratio: float = Field(ge=0, le=1)
    maximum_unique_growth_ratio: float = Field(ge=0)
    baseline_unique_counts: dict[str, int] = {}


class QualityFinding(BaseModel):
    """One quality result."""

    severity: str
    code: str
    message: str


class QualityResult(BaseModel):
    """Aggregate profile quality decision."""

    threshold_version: str
    passed: bool
    findings: tuple[QualityFinding, ...]


def load_thresholds(path: Path) -> QualityThresholds:
    """Load versioned quality thresholds."""
    return QualityThresholds.model_validate_json(path.read_text(encoding="utf-8"))


def evaluate_profile(profile: DatasetProfile, thresholds: QualityThresholds) -> QualityResult:
    """Apply Phase 1 thresholds to a sanitized profile."""
    findings: list[QualityFinding] = []
    if not thresholds.minimum_rows <= profile.rows <= thresholds.maximum_rows:
        findings.append(
            QualityFinding(
                severity="error",
                code="ROW_COUNT_OUT_OF_RANGE",
                message=f"row count {profile.rows} is outside configured range",
            )
        )
    missing_columns = sorted(set(thresholds.required_columns) - set(profile.column_names))
    if missing_columns:
        findings.append(
            QualityFinding(
                severity="error",
                code="MISSING_REQUIRED_COLUMNS",
                message=", ".join(missing_columns),
            )
        )
    columns = {column.name: column for column in profile.column_profiles}
    for name, maximum in thresholds.maximum_missing_ratios.items():
        column = columns.get(name)
        if column is None:
            continue
        if column.missing_ratio > maximum:
            findings.append(
                QualityFinding(
                    severity="error",
                    code="MISSING_RATIO_EXCEEDED",
                    message=f"{name}: {column.missing_ratio:.6f} > {maximum:.6f}",
                )
            )
    for name, maximum in thresholds.maximum_invalid_ratios.items():
        parsed = profile.parsed_fields.get(name)
        if parsed is not None and parsed.invalid_ratio > maximum:
            findings.append(
                QualityFinding(
                    severity="error",
                    code="INVALID_RATIO_EXCEEDED",
                    message=f"{name}: {parsed.invalid_ratio:.6f} > {maximum:.6f}",
                )
            )
    duplicate_ratio = profile.duplicate_profile.name_location_rows_in_groups / profile.rows
    if duplicate_ratio > thresholds.warning_duplicate_group_ratio:
        findings.append(
            QualityFinding(
                severity="warning",
                code="HIGH_DUPLICATE_GROUP_RATIO",
                message=f"name/location grouped-row ratio is {duplicate_ratio:.6f}",
            )
        )
    actual_unique_counts = {
        "locations": profile.unique_locations,
        "cuisines": profile.unique_cuisines,
        "restaurant_types": profile.unique_restaurant_types,
    }
    for name, baseline in thresholds.baseline_unique_counts.items():
        actual = actual_unique_counts.get(name)
        maximum = baseline * (1 + thresholds.maximum_unique_growth_ratio)
        if actual is not None and actual > maximum:
            findings.append(
                QualityFinding(
                    severity="warning",
                    code="UNIQUE_COUNT_GROWTH",
                    message=f"{name}: {actual} > {maximum:.2f}",
                )
            )
    return QualityResult(
        threshold_version=thresholds.version,
        passed=not any(finding.severity == "error" for finding in findings),
        findings=tuple(findings),
    )
