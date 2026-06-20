"""Tests for secure, typed configuration behavior."""

from pathlib import Path

import pytest
from pydantic import SecretStr, ValidationError

from restaurant_recommender.settings import LLMMode, LogLevel, Settings, load_settings


def test_default_settings_are_safe(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.chdir(tmp_path)

    settings = load_settings()

    assert settings.llm_mode is LLMMode.DISABLED
    assert settings.llm_api_key is None
    assert settings.allow_automatic_relaxation is False
    assert settings.max_free_text_length == 1000
    assert settings.max_result_count == 10
    assert settings.log_level is LogLevel.INFO
    assert settings.catalog_artifact_path == Path("data/processed/catalog.parquet")


def test_provider_mode_requires_model_and_api_key(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    monkeypatch.chdir(tmp_path)
    with pytest.raises(ValidationError) as exc_info:
        Settings(llm_mode=LLMMode.GROQ)

    message = str(exc_info.value)
    assert "GROQ_MODEL" in message
    assert "GROQ_API_KEY" in message


def test_provider_mode_accepts_complete_configuration(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    monkeypatch.chdir(tmp_path)
    settings = Settings(
        llm_mode=LLMMode.GROQ,
        llm_model="test-model",
        llm_api_key=SecretStr("secret-value"),
    )

    assert settings.llm_mode is LLMMode.GROQ
    assert settings.llm_api_key is not None
    assert settings.llm_api_key.get_secret_value() == "secret-value"
    assert "secret-value" not in repr(settings)


def test_paths_are_platform_safe_path_objects(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    monkeypatch.chdir(tmp_path)
    settings = Settings(
        catalog_artifact_path=Path("data") / "processed" / "catalog.parquet",
        catalog_manifest_path=Path("data") / "processed" / "catalog.manifest.json",
    )

    assert isinstance(settings.catalog_artifact_path, Path)
    assert settings.catalog_artifact_path.name == "catalog.parquet"
    assert settings.catalog_manifest_path.name == "catalog.manifest.json"


def test_numeric_limits_are_validated(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.chdir(tmp_path)
    with pytest.raises(ValidationError):
        Settings(max_result_count=0)

    with pytest.raises(ValidationError):
        Settings(llm_timeout_seconds=0)
