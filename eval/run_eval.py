"""Run the Phase 8 release evaluation suite against the local FastAPI app."""

from __future__ import annotations

import argparse
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from fastapi.testclient import TestClient

from restaurant_recommender.api import create_app
from restaurant_recommender.evaluation import evaluate_cases, load_cases, write_report
from restaurant_recommender.settings import LLMMode, load_settings

SUITE_VERSION = "phase8.v1"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--cases",
        type=Path,
        default=Path("eval/cases.phase8.v1.jsonl"),
        help="JSONL case file to run.",
    )
    parser.add_argument(
        "--json-output",
        type=Path,
        default=Path("docs/reports/phase-8/release-evaluation.json"),
        help="Machine-readable report path.",
    )
    parser.add_argument(
        "--markdown-output",
        type=Path,
        default=Path("docs/reports/phase-8/release-evaluation.md"),
        help="Human-readable report path.",
    )
    parser.add_argument(
        "--use-configured-llm",
        action="store_true",
        help="Use configured LLM mode instead of forcing disabled mode.",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    settings = load_settings()
    if not args.use_configured_llm:
        settings = settings.model_copy(
            update={"llm_mode": LLMMode.DISABLED, "llm_model": None, "llm_api_key": None}
        )
    cases = load_cases(args.cases)
    with TestClient(create_app(settings=settings)) as client:

        def send(payload: dict[str, Any]) -> tuple[int, dict[str, Any]]:
            response = client.post("/api/v1/recommendations", json=payload)
            return response.status_code, response.json()

        report = evaluate_cases(
            suite_version=SUITE_VERSION,
            cases=cases,
            send=send,
            generated_at_utc=datetime.now(UTC).isoformat(),
        )
    write_report(report, json_path=args.json_output, markdown_path=args.markdown_output)
    if report.summary.failed:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
