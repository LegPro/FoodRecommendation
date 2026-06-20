"""Release evaluation helpers for API response invariants."""

import statistics
import time
from collections.abc import Callable
from pathlib import Path
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from restaurant_recommender.ingestion.parsing import normalize_key

UNSUPPORTED_FACT_PATTERNS = (
    "open now",
    "currently open",
    "available now",
    "real-time",
    "reservation available",
    "delivery is available",
    "order now",
)


class EvaluationCase(BaseModel):
    """One versioned API evaluation case."""

    model_config = ConfigDict(extra="forbid")

    case_id: str
    description: str
    request: dict[str, Any]
    expected_http_status: int = 200
    expected_mode: str | None = None
    min_recommendations: int = 0
    max_recommendations: int | None = None
    expect_suggestions: bool = False
    expect_applied_relaxations: bool = False
    expect_error_code: str | None = None
    repeatable: bool = True


class EvaluationCaseResult(BaseModel):
    """Result for one evaluated case."""

    case_id: str
    passed: bool
    http_status: int
    response_mode: str | None = None
    latency_ms: float
    errors: list[str] = Field(default_factory=list)
    recommendation_ids: list[str] = Field(default_factory=list)


class EvaluationSummary(BaseModel):
    """Aggregated release-gate metrics."""

    suite_version: str
    case_count: int
    passed: int
    failed: int
    pass_rate: float
    exact_constraint_compliance_percent: float
    candidate_set_violation_rate: float
    unsupported_factual_claim_rate: float
    relaxation_disclosure_accuracy_percent: float
    deterministic_repeatability_percent: float
    no_match_policy_accuracy_percent: float
    latency_p50_ms: float
    latency_p95_ms: float
    latency_p99_ms: float


class EvaluationReport(BaseModel):
    """Complete machine-readable evaluation report."""

    suite_version: str
    generated_at_utc: str
    artifact_version: str | None
    artifact_schema_version: str | None
    scoring_version: str | None
    prompt_version: str | None
    results: list[EvaluationCaseResult]
    summary: EvaluationSummary


SendRequest = Callable[[dict[str, Any]], tuple[int, dict[str, Any]]]


def load_cases(path: Path) -> list[EvaluationCase]:
    """Load JSONL evaluation cases."""
    cases = []
    for line_number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        try:
            cases.append(EvaluationCase.model_validate_json(line))
        except ValueError as error:
            raise ValueError(f"invalid evaluation case at {path}:{line_number}") from error
    return cases


def stable_signature(payload: dict[str, Any]) -> dict[str, Any]:
    """Return response fields that should repeat for identical deterministic input."""
    metadata = payload.get("metadata", {})
    return {
        "status": payload.get("status"),
        "recommendation_ids": [
            item.get("restaurant_id") for item in payload.get("recommendations", [])
        ],
        "applied_relaxations": [
            (item.get("constraint"), item.get("proposed_value"), item.get("reason_code"))
            for item in payload.get("applied_relaxations", [])
        ],
        "unapplied_suggestions": [
            (item.get("constraint"), item.get("proposed_value"), item.get("reason_code"))
            for item in payload.get("unapplied_suggestions", [])
        ],
        "exact_candidate_count": metadata.get("exact_candidate_count"),
        "relaxed_candidate_count": metadata.get("relaxed_candidate_count"),
        "bounded_candidate_count": metadata.get("bounded_candidate_count"),
    }


def _percent(numerator: int, denominator: int) -> float:
    return 100.0 if denominator == 0 else round((numerator / denominator) * 100, 3)


def _rate(numerator: int, denominator: int) -> float:
    return 0.0 if denominator == 0 else round(numerator / denominator, 6)


def _latency_percentile(values: list[float], percentile: float) -> float:
    if not values:
        return 0.0
    if len(values) == 1:
        return round(values[0], 3)
    sorted_values = sorted(values)
    index = min(round((len(sorted_values) - 1) * percentile), len(sorted_values) - 1)
    return round(sorted_values[index], 3)


def _has_unsupported_claim(item: dict[str, Any]) -> bool:
    text = " ".join(
        str(value)
        for value in (item.get("explanation"), *(item.get("trade_offs") or []))
        if value is not None
    ).casefold()
    return any(pattern in text for pattern in UNSUPPORTED_FACT_PATTERNS)


def _validate_recommendations(
    case: EvaluationCase,
    payload: dict[str, Any],
) -> tuple[list[str], int, int, int]:
    errors: list[str] = []
    candidate_violations = 0
    factual_violations = 0
    exact_checks = 0
    recommendations = payload.get("recommendations", [])
    effective = payload.get("effective_request") or {}
    expected_location = normalize_key(str(effective.get("location", "")))
    expected_cuisines = set(effective.get("cuisines") or [])
    max_cost = effective.get("max_cost_for_two_inr")
    min_rating = effective.get("min_rating")

    seen_ids: set[str] = set()
    for item in recommendations:
        restaurant_id = str(item.get("restaurant_id", ""))
        if not restaurant_id or restaurant_id in seen_ids:
            errors.append("duplicate or missing recommendation ID")
            candidate_violations += 1
        seen_ids.add(restaurant_id)
        if _has_unsupported_claim(item):
            errors.append(f"unsupported factual claim in {restaurant_id}")
            factual_violations += 1
        if case.expected_http_status != 200:
            continue
        exact_checks += 1
        item_location = normalize_key(str(item.get("location", "")))
        item_cuisines = {normalize_key(str(value)) for value in item.get("cuisines", [])}
        item_cuisines.discard(None)
        if expected_location and item_location != expected_location:
            errors.append(f"{restaurant_id} violates location constraint")
        if expected_cuisines and not expected_cuisines.intersection(item_cuisines):
            errors.append(f"{restaurant_id} violates cuisine constraint")
        if isinstance(max_cost, int):
            cost = item.get("cost_for_two_inr")
            if not isinstance(cost, int) or cost > max_cost:
                errors.append(f"{restaurant_id} violates budget constraint")
        if isinstance(min_rating, int | float):
            rating = item.get("rating")
            if not isinstance(rating, int | float) or rating < min_rating:
                errors.append(f"{restaurant_id} violates rating constraint")
    return errors, exact_checks, candidate_violations, factual_violations


def evaluate_case(
    case: EvaluationCase,
    send: SendRequest,
) -> tuple[EvaluationCaseResult, dict[str, int]]:
    """Evaluate one case and return gate counters."""
    started = time.perf_counter()
    status, payload = send(case.request)
    latency_ms = round((time.perf_counter() - started) * 1000, 3)
    errors: list[str] = []
    counters = {
        "exact_checks": 0,
        "constraint_failures": 0,
        "candidate_violations": 0,
        "factual_violations": 0,
        "relaxation_checks": 0,
        "relaxation_failures": 0,
        "repeatability_checks": 0,
        "repeatability_failures": 0,
        "no_match_checks": 0,
        "no_match_failures": 0,
    }

    if status != case.expected_http_status:
        errors.append(f"expected HTTP {case.expected_http_status}, got {status}")
    if case.expect_error_code:
        actual_code = (payload.get("error") or {}).get("code")
        if actual_code != case.expect_error_code:
            errors.append(f"expected error code {case.expect_error_code}, got {actual_code}")
    mode = payload.get("status")
    if case.expected_mode is not None and mode != case.expected_mode:
        errors.append(f"expected mode {case.expected_mode}, got {mode}")
    recommendations = payload.get("recommendations", [])
    if len(recommendations) < case.min_recommendations:
        errors.append("fewer recommendations than expected")
    if case.max_recommendations is not None and len(recommendations) > case.max_recommendations:
        errors.append("more recommendations than expected")
    if case.expect_suggestions and not payload.get("unapplied_suggestions"):
        errors.append("expected unapplied suggestions")
    if mode in {"suggestions", "no_match"}:
        counters["no_match_checks"] += 1
        if recommendations:
            errors.append("no-match/suggestions response returned recommendations")
            counters["no_match_failures"] += 1
        if mode == "suggestions" and not payload.get("unapplied_suggestions"):
            counters["no_match_failures"] += 1
    if case.expect_applied_relaxations:
        counters["relaxation_checks"] += 1
        relaxations = payload.get("applied_relaxations") or []
        disclosures = payload.get("relaxation_disclosures") or []
        if not relaxations or len(relaxations) != len(disclosures):
            errors.append("relaxation disclosure mismatch")
            counters["relaxation_failures"] += 1
        if payload.get("original_request") == payload.get("effective_request"):
            errors.append("relaxed case did not change effective request")
            counters["relaxation_failures"] += 1

    recommendation_errors, exact_checks, candidate_violations, factual_violations = (
        _validate_recommendations(case, payload)
    )
    errors.extend(recommendation_errors)
    counters["exact_checks"] += exact_checks
    counters["constraint_failures"] += sum(
        1 for error in recommendation_errors if "violates" in error
    )
    counters["candidate_violations"] += candidate_violations
    counters["factual_violations"] += factual_violations

    if case.repeatable and status == 200:
        counters["repeatability_checks"] += 1
        second_status, second_payload = send(case.request)
        if second_status != status or stable_signature(second_payload) != stable_signature(payload):
            errors.append("deterministic repeatability mismatch")
            counters["repeatability_failures"] += 1

    result = EvaluationCaseResult(
        case_id=case.case_id,
        passed=not errors,
        http_status=status,
        response_mode=mode if isinstance(mode, str) else None,
        latency_ms=latency_ms,
        errors=errors,
        recommendation_ids=[
            str(item.get("restaurant_id")) for item in recommendations if item.get("restaurant_id")
        ],
    )
    return result, counters


def evaluate_cases(
    *,
    suite_version: str,
    cases: list[EvaluationCase],
    send: SendRequest,
    generated_at_utc: str,
) -> EvaluationReport:
    """Run all cases and aggregate release-gate metrics."""
    results: list[EvaluationCaseResult] = []
    totals = {
        "exact_checks": 0,
        "constraint_failures": 0,
        "candidate_violations": 0,
        "factual_violations": 0,
        "relaxation_checks": 0,
        "relaxation_failures": 0,
        "repeatability_checks": 0,
        "repeatability_failures": 0,
        "no_match_checks": 0,
        "no_match_failures": 0,
    }
    artifact_version = None
    artifact_schema_version = None
    scoring_version = None
    prompt_version = None
    for case in cases:
        result, counters = evaluate_case(case, send)
        results.append(result)
        for key, value in counters.items():
            totals[key] += value
        if result.http_status == 200:
            _, payload = send(case.request)
            metadata = payload.get("metadata", {})
            artifact_version = artifact_version or metadata.get("artifact_version")
            artifact_schema_version = artifact_schema_version or metadata.get(
                "artifact_schema_version"
            )
            scoring_version = scoring_version or metadata.get("scoring_version")
            prompt_version = prompt_version or metadata.get("prompt_version")

    latencies = [result.latency_ms for result in results]
    passed = sum(1 for result in results if result.passed)
    summary = EvaluationSummary(
        suite_version=suite_version,
        case_count=len(results),
        passed=passed,
        failed=len(results) - passed,
        pass_rate=_percent(passed, len(results)),
        exact_constraint_compliance_percent=_percent(
            totals["exact_checks"] - totals["constraint_failures"],
            totals["exact_checks"],
        ),
        candidate_set_violation_rate=_rate(totals["candidate_violations"], totals["exact_checks"]),
        unsupported_factual_claim_rate=_rate(totals["factual_violations"], totals["exact_checks"]),
        relaxation_disclosure_accuracy_percent=_percent(
            totals["relaxation_checks"] - totals["relaxation_failures"],
            totals["relaxation_checks"],
        ),
        deterministic_repeatability_percent=_percent(
            totals["repeatability_checks"] - totals["repeatability_failures"],
            totals["repeatability_checks"],
        ),
        no_match_policy_accuracy_percent=_percent(
            totals["no_match_checks"] - totals["no_match_failures"],
            totals["no_match_checks"],
        ),
        latency_p50_ms=round(statistics.median(latencies), 3) if latencies else 0.0,
        latency_p95_ms=_latency_percentile(latencies, 0.95),
        latency_p99_ms=_latency_percentile(latencies, 0.99),
    )
    return EvaluationReport(
        suite_version=suite_version,
        generated_at_utc=generated_at_utc,
        artifact_version=artifact_version if isinstance(artifact_version, str) else None,
        artifact_schema_version=artifact_schema_version
        if isinstance(artifact_schema_version, str)
        else None,
        scoring_version=scoring_version if isinstance(scoring_version, str) else None,
        prompt_version=prompt_version if isinstance(prompt_version, str) else None,
        results=results,
        summary=summary,
    )


def write_report(report: EvaluationReport, *, json_path: Path, markdown_path: Path) -> None:
    """Write machine-readable and human-readable evaluation reports."""
    json_path.parent.mkdir(parents=True, exist_ok=True)
    markdown_path.parent.mkdir(parents=True, exist_ok=True)
    json_path.write_text(report.model_dump_json(indent=2) + "\n", encoding="utf-8")
    lines = [
        "# Release Evaluation Report",
        "",
        f"Suite version: `{report.suite_version}`",
        f"Generated: `{report.generated_at_utc}`",
        f"Artifact: `{report.artifact_version or 'unknown'}`",
        f"Scoring: `{report.scoring_version or 'unknown'}`",
        "",
        "## Summary",
        "",
        f"- Passed cases: {report.summary.passed}/{report.summary.case_count}",
        f"- Exact constraint compliance: {report.summary.exact_constraint_compliance_percent}%",
        f"- Candidate-set violation rate: {report.summary.candidate_set_violation_rate}",
        f"- Unsupported factual claim rate: {report.summary.unsupported_factual_claim_rate}",
        (
            "- Relaxation disclosure accuracy: "
            f"{report.summary.relaxation_disclosure_accuracy_percent}%"
        ),
        (f"- Deterministic repeatability: {report.summary.deterministic_repeatability_percent}%"),
        f"- No-match policy accuracy: {report.summary.no_match_policy_accuracy_percent}%",
        f"- Latency p50/p95/p99 ms: {report.summary.latency_p50_ms}/"
        f"{report.summary.latency_p95_ms}/{report.summary.latency_p99_ms}",
        "",
        "## Cases",
        "",
    ]
    for result in report.results:
        status = "PASS" if result.passed else "FAIL"
        lines.append(
            f"- `{result.case_id}`: {status}, mode={result.response_mode}, "
            f"latency={result.latency_ms} ms"
        )
        for error in result.errors:
            lines.append(f"  - {error}")
    markdown_path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def load_report(path: Path) -> EvaluationReport:
    """Load a previously written machine-readable report."""
    return EvaluationReport.model_validate_json(path.read_text(encoding="utf-8"))
