"""Tests for release evaluation helpers."""

import json
from pathlib import Path

import pytest

from restaurant_recommender.evaluation import (
    EvaluationCase,
    evaluate_case,
    evaluate_cases,
    load_cases,
    load_report,
    stable_signature,
    write_report,
)


def payload(*, status: str = "exact") -> dict[str, object]:
    return {
        "status": status,
        "original_request": {
            "location": "indiranagar",
            "cuisines": ["italian"],
            "max_cost_for_two_inr": 1200,
            "min_rating": None,
            "online_order": None,
            "book_table": None,
            "restaurant_types": [],
        },
        "effective_request": {
            "location": "indiranagar",
            "cuisines": ["italian"],
            "max_cost_for_two_inr": 1200,
            "min_rating": None,
            "online_order": None,
            "book_table": None,
            "restaurant_types": [],
        },
        "recommendations": [
            {
                "restaurant_id": "rst_alpha",
                "rank": 1,
                "name": "Alpha",
                "location": "Indiranagar",
                "cuisines": ["Italian"],
                "rating": 4.5,
                "votes": 10,
                "cost_for_two_inr": 1000,
                "reason_codes": ["LOCATION_MATCH"],
                "explanation": "Grounded historical recommendation.",
                "trade_offs": [],
            }
        ],
        "applied_relaxations": [],
        "unapplied_suggestions": [],
        "metadata": {
            "request_id": "req-1",
            "exact_candidate_count": 1,
            "relaxed_candidate_count": 0,
            "bounded_candidate_count": 1,
        },
    }


def test_stable_signature_omits_request_id() -> None:
    first = payload()
    second = payload()
    assert isinstance(first["metadata"], dict)
    assert isinstance(second["metadata"], dict)
    first["metadata"]["request_id"] = "one"
    second["metadata"]["request_id"] = "two"

    assert stable_signature(first) == stable_signature(second)


def test_evaluate_case_validates_constraint_compliance_and_repeatability() -> None:
    case = EvaluationCase(
        case_id="test",
        description="valid case",
        request={
            "location": "Indiranagar",
            "cuisines": ["Italian"],
            "max_cost_for_two_inr": 1200,
        },
        expected_mode="exact",
        min_recommendations=1,
    )

    result, counters = evaluate_case(case, lambda _request: (200, payload()))

    assert result.passed
    assert counters["constraint_failures"] == 0
    assert counters["repeatability_failures"] == 0


def test_evaluate_case_rejects_unsupported_claims() -> None:
    bad_payload = payload()
    recommendations = bad_payload["recommendations"]
    assert isinstance(recommendations, list)
    recommendations[0]["explanation"] = "This restaurant is open now."
    case = EvaluationCase(
        case_id="bad",
        description="bad factual claim",
        request={"location": "Indiranagar", "cuisines": ["Italian"], "max_cost_for_two_inr": 1200},
        expected_mode="exact",
    )

    result, counters = evaluate_case(case, lambda _request: (200, bad_payload))

    assert not result.passed
    assert counters["factual_violations"] == 1


def test_load_cases_reads_jsonl_and_reports_line_errors(tmp_path: Path) -> None:
    cases = tmp_path / "cases.jsonl"
    cases.write_text(
        "\n".join(
            [
                "# comment",
                json.dumps(
                    {
                        "case_id": "valid",
                        "description": "valid",
                        "request": {
                            "location": "Indiranagar",
                            "cuisines": ["Italian"],
                            "max_cost_for_two_inr": 1200,
                        },
                    }
                ),
            ]
        ),
        encoding="utf-8",
    )
    assert load_cases(cases)[0].case_id == "valid"

    cases.write_text("{bad-json", encoding="utf-8")
    with pytest.raises(ValueError, match="invalid evaluation case"):
        load_cases(cases)


def test_evaluate_case_checks_error_responses_and_recommendation_counts() -> None:
    error_case = EvaluationCase(
        case_id="unknown",
        description="unknown location",
        request={"location": "Missing", "cuisines": ["Italian"], "max_cost_for_two_inr": 1200},
        expected_http_status=400,
        expect_error_code="UNKNOWN_LOCATION",
        repeatable=False,
    )
    result, _ = evaluate_case(
        error_case,
        lambda _request: (400, {"error": {"code": "UNKNOWN_LOCATION"}}),
    )
    assert result.passed

    count_case = EvaluationCase(
        case_id="count",
        description="count checks",
        request={"location": "Indiranagar", "cuisines": ["Italian"], "max_cost_for_two_inr": 1200},
        expected_mode="exact",
        min_recommendations=2,
        max_recommendations=0,
        repeatable=False,
    )
    result, _ = evaluate_case(count_case, lambda _request: (200, payload()))
    assert not result.passed
    assert "fewer recommendations than expected" in result.errors
    assert "more recommendations than expected" in result.errors


def test_evaluate_case_checks_suggestions_and_no_match_policy() -> None:
    suggestions_payload = payload(status="suggestions")
    suggestions_payload["recommendations"] = []
    suggestions_payload["unapplied_suggestions"] = [
        {"constraint": "max_cost_for_two_inr", "proposed_value": 250, "reason_code": "INCREASE"}
    ]
    case = EvaluationCase(
        case_id="suggestions",
        description="suggestions",
        request={"location": "Indiranagar", "cuisines": ["Italian"], "max_cost_for_two_inr": 10},
        expected_mode="suggestions",
        expect_suggestions=True,
    )
    result, counters = evaluate_case(case, lambda _request: (200, suggestions_payload))
    assert result.passed
    assert counters["no_match_checks"] == 1

    bad_payload = payload(status="no_match")
    bad_case = case.model_copy(update={"case_id": "bad", "expected_mode": "no_match"})
    result, counters = evaluate_case(bad_case, lambda _request: (200, bad_payload))
    assert not result.passed
    assert counters["no_match_failures"] == 1


def test_evaluate_case_checks_relaxation_disclosures_and_repeatability() -> None:
    relaxed_payload = payload(status="relaxed")
    relaxed_payload["effective_request"] = {
        "location": "indiranagar",
        "cuisines": ["italian"],
        "max_cost_for_two_inr": 1500,
        "min_rating": None,
        "online_order": None,
        "book_table": None,
        "restaurant_types": [],
    }
    relaxed_payload["applied_relaxations"] = [
        {
            "constraint": "max_cost_for_two_inr",
            "proposed_value": 1500,
            "reason_code": "INCREASE_BUDGET",
        }
    ]
    relaxed_payload["relaxation_disclosures"] = ["Increased budget."]
    case = EvaluationCase(
        case_id="relaxed",
        description="relaxed",
        request={"location": "Indiranagar", "cuisines": ["Italian"], "max_cost_for_two_inr": 10},
        expected_mode="relaxed",
        expect_applied_relaxations=True,
    )
    result, counters = evaluate_case(case, lambda _request: (200, relaxed_payload))
    assert result.passed
    assert counters["relaxation_failures"] == 0

    second = relaxed_payload.copy()
    second["metadata"] = {"exact_candidate_count": 99}
    calls = iter([(200, relaxed_payload), (200, second)])
    result, counters = evaluate_case(case, lambda _request: next(calls))
    assert not result.passed
    assert counters["repeatability_failures"] == 1


def test_evaluate_case_detects_constraint_and_candidate_violations() -> None:
    bad = payload()
    recommendations = bad["recommendations"]
    assert isinstance(recommendations, list)
    recommendations.append(recommendations[0].copy())
    recommendations[0]["location"] = "Koramangala"
    recommendations[0]["cuisines"] = ["Chinese"]
    recommendations[0]["cost_for_two_inr"] = 1300
    recommendations[0]["rating"] = 3.0
    effective = bad["effective_request"]
    assert isinstance(effective, dict)
    effective["min_rating"] = 4.0
    case = EvaluationCase(
        case_id="violations",
        description="violations",
        request={"location": "Indiranagar", "cuisines": ["Italian"], "max_cost_for_two_inr": 1200},
        expected_mode="exact",
        repeatable=False,
    )

    result, counters = evaluate_case(case, lambda _request: (200, bad))

    assert not result.passed
    assert counters["candidate_violations"] == 1
    assert counters["constraint_failures"] >= 4


def test_evaluate_cases_and_write_report(tmp_path: Path) -> None:
    cases = [
        EvaluationCase(
            case_id="valid",
            description="valid",
            request={
                "location": "Indiranagar",
                "cuisines": ["Italian"],
                "max_cost_for_two_inr": 1200,
            },
            expected_mode="exact",
            min_recommendations=1,
        )
    ]

    report = evaluate_cases(
        suite_version="test-suite",
        cases=cases,
        send=lambda _request: (200, payload()),
        generated_at_utc="2026-06-20T00:00:00Z",
    )

    assert report.summary.pass_rate == 100.0
    assert report.summary.exact_constraint_compliance_percent == 100.0
    assert report.summary.candidate_set_violation_rate == 0.0
    assert report.summary.unsupported_factual_claim_rate == 0.0
    assert report.summary.latency_p50_ms >= 0

    json_path = tmp_path / "report.json"
    markdown_path = tmp_path / "report.md"
    write_report(report, json_path=json_path, markdown_path=markdown_path)

    assert load_report(json_path).suite_version == "test-suite"
    assert "Release Evaluation Report" in markdown_path.read_text(encoding="utf-8")
