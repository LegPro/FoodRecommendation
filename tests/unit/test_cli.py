"""Tests for project status and Phase 1 data commands."""

import csv
import hashlib
import json
import shutil
from pathlib import Path

from typer.testing import CliRunner

from restaurant_recommender.cli import app
from restaurant_recommender.ingestion.source import DatasetSource

runner = CliRunner()
FIXTURE = Path(__file__).parents[1] / "fixtures" / "zomato_sample.csv"


def data_environment(tmp_path: Path) -> tuple[dict[str, str], Path]:
    data = tmp_path / "sample.csv"
    shutil.copyfile(FIXTURE, data)
    payload = data.read_bytes()
    with data.open(encoding="utf-8", newline="") as source_file:
        columns = tuple(next(csv.reader(source_file)))
    source = DatasetSource(
        dataset_id="test/zomato",
        revision="a" * 40,
        filename=data.name,
        download_url="https://example.test/sample.csv",
        size_bytes=len(payload),
        sha256=hashlib.sha256(payload).hexdigest(),
        upstream_dataset="test/upstream",
        upstream_version="1",
        data_as_of="2019-03-15",
        expected_columns=columns,
    )
    source_path = tmp_path / "source.json"
    source_path.write_text(source.model_dump_json(), encoding="utf-8")
    thresholds_path = tmp_path / "thresholds.json"
    thresholds_path.write_text(
        json.dumps(
            {
                "version": "test",
                "minimum_rows": 1,
                "maximum_rows": 10,
                "required_columns": ["name", "location"],
                "maximum_missing_ratios": {"name": 0, "location": 0},
                "maximum_invalid_ratios": {
                    "rating": 1,
                    "votes": 1,
                    "cost": 1,
                    "online_order": 1,
                    "book_table": 1,
                },
                "warning_duplicate_group_ratio": 1,
                "maximum_unique_growth_ratio": 1,
                "baseline_unique_counts": {"locations": 1},
            }
        ),
        encoding="utf-8",
    )
    scoring_path = tmp_path / "scoring.json"
    scoring_path.write_text(
        json.dumps(
            {
                "version": "test-score",
                "candidate_bound": 2,
                "prior_vote_count": 50,
                "weights": {
                    "confidence_adjusted_rating": 0.45,
                    "vote_confidence": 0.20,
                    "budget_fit": 0.15,
                    "cuisine_coverage": 0.15,
                    "soft_preference_match": 0.05,
                },
            }
        ),
        encoding="utf-8",
    )
    aliases_path = tmp_path / "aliases.json"
    aliases_path.write_text(
        json.dumps(
            {
                "version": "test-aliases",
                "locations": {"indra": "Indiranagar"},
                "cuisines": {"italian food": "Italian"},
                "restaurant_types": {},
            }
        ),
        encoding="utf-8",
    )
    return (
        {
            "DATASET_SOURCE_CONFIG_PATH": str(source_path),
            "RAW_DATASET_PATH": str(data),
            "QUALITY_THRESHOLDS_PATH": str(thresholds_path),
            "ARTIFACT_SCHEMA_PATH": str(
                Path(__file__).parents[2] / "config" / "artifact-schema.v1.json"
            ),
            "PROCESSED_DATA_DIR": str(tmp_path / "processed"),
            "ACTIVE_ARTIFACT_POINTER": str(tmp_path / "processed" / "active.json"),
            "SCORING_CONFIG_PATH": str(scoring_path),
            "VOCABULARY_ALIASES_PATH": str(aliases_path),
            "LLM_MODE": "disabled",
        },
        data,
    )


def test_status_uses_safe_defaults() -> None:
    result = runner.invoke(app, ["status"], env={"LLM_MODE": "disabled"})

    assert result.exit_code == 0
    assert "llm mode: disabled" in result.stdout
    assert "automatic relaxation: False" in result.stdout
    assert "catalog artifact" not in result.stdout


def test_status_can_show_non_sensitive_paths() -> None:
    result = runner.invoke(app, ["status", "--show-paths"], env={"LLM_MODE": "disabled"})

    assert result.exit_code == 0
    assert "catalog artifact:" in result.stdout
    assert "catalog manifest:" in result.stdout


def test_status_never_prints_api_key() -> None:
    result = runner.invoke(
        app,
        ["status"],
        env={
            "LLM_MODE": "provider",
            "LLM_MODEL": "test-model",
            "LLM_API_KEY": "do-not-print-this",
        },
    )

    assert result.exit_code == 0
    assert "do-not-print-this" not in result.stdout


def test_data_source_info_and_verification(tmp_path: Path) -> None:
    env, data = data_environment(tmp_path)

    info = runner.invoke(app, ["data", "source-info"], env=env)
    verified = runner.invoke(app, ["data", "verify-source"], env=env)

    assert info.exit_code == 0
    assert "test/zomato" in info.stdout
    assert verified.exit_code == 0
    assert '"valid": true' in verified.stdout

    data.write_text("corrupt", encoding="utf-8")
    invalid = runner.invoke(app, ["data", "verify-source"], env=env)
    assert invalid.exit_code == 1
    assert '"valid": false' in invalid.stdout


def test_data_acquire_reuses_valid_source_and_rejects_invalid_destination(tmp_path: Path) -> None:
    env, data = data_environment(tmp_path)

    existing = runner.invoke(app, ["data", "acquire"], env=env)
    assert existing.exit_code == 0
    assert '"valid": true' in existing.stdout

    data.write_text("corrupt", encoding="utf-8")
    invalid = runner.invoke(app, ["data", "acquire"], env=env)
    assert invalid.exit_code == 1
    assert "does not match the pinned source" in invalid.stderr


def test_data_profile_writes_sanitized_report(tmp_path: Path) -> None:
    env, _ = data_environment(tmp_path)
    output = tmp_path / "reports" / "profile.json"

    result = runner.invoke(app, ["data", "profile", "--output", str(output)], env=env)

    assert result.exit_code == 0
    report = output.read_text(encoding="utf-8")
    assert '"passed": true' in report
    assert '"rows": 4' in report
    assert "private text" not in report
    assert "1111111111" not in report


def test_data_profile_rejects_unverified_source(tmp_path: Path) -> None:
    env, data = data_environment(tmp_path)
    data.write_text("corrupt", encoding="utf-8")

    result = runner.invoke(app, ["data", "profile"], env=env)

    assert result.exit_code == 1
    assert '"valid": false' in result.stderr


def test_data_build_validate_and_inspect_commands(tmp_path: Path) -> None:
    env, _ = data_environment(tmp_path)

    built = runner.invoke(app, ["data", "build"], env=env)
    assert built.exit_code == 0
    result = json.loads(built.stdout)
    assert result["served_restaurants"] == 2
    assert result["rejected_rows"] == 1

    validated = runner.invoke(app, ["data", "validate"], env=env)
    assert validated.exit_code == 0
    assert '"valid": true' in validated.stdout

    import polars as pl

    first_id = pl.read_parquet(result["artifact_path"]).get_column("id")[0]
    inspected = runner.invoke(app, ["data", "inspect", first_id], env=env)
    assert inspected.exit_code == 0
    assert first_id in inspected.stdout
    assert "reviews_list" not in inspected.stdout

    missing = runner.invoke(app, ["data", "inspect", "rst_missing"], env=env)
    assert missing.exit_code == 1
    assert "not found" in missing.stderr


def test_catalog_and_recommendation_commands(tmp_path: Path) -> None:
    env, _ = data_environment(tmp_path)
    built = runner.invoke(app, ["data", "build"], env=env)
    assert built.exit_code == 0

    metadata = runner.invoke(app, ["catalog", "metadata"], env=env)
    locations = runner.invoke(app, ["catalog", "locations"], env=env)
    cuisines = runner.invoke(app, ["catalog", "cuisines", "--location", "indra"], env=env)
    recommendation = runner.invoke(
        app,
        [
            "recommend",
            "--location",
            "indra",
            "--cuisine",
            "italian food",
            "--max-cost",
            "1200",
            "--count",
            "1",
            "--free-text",
            "pasta cafe",
        ],
        env=env,
    )
    unknown = runner.invoke(
        app,
        [
            "recommend",
            "--location",
            "Missing Place",
            "--cuisine",
            "Italian",
            "--max-cost",
            "1200",
        ],
        env=env,
    )

    assert metadata.exit_code == 0
    assert '"artifact_version"' in metadata.stdout
    assert locations.exit_code == 0
    assert "Indiranagar" in locations.stdout
    assert cuisines.exit_code == 0
    assert "Italian" in cuisines.stdout

    assert recommendation.exit_code == 0
    payload = json.loads(recommendation.stdout)
    assert payload["status"] == "ok"
    assert payload["metadata"]["artifact_version"]
    assert payload["scoring"]["scoring_version"] == "test-score"
    assert payload["recommendations"][0]["restaurant_id"].startswith("rst_")
    assert payload["recommendations"][0]["name"] == "Alpha"
    assert "static historical dataset" in payload["static_dataset_warning"]

    assert unknown.exit_code == 2
    assert json.loads(unknown.stdout)["status"] == "invalid_request"
