"""Minimal package-level integration tests."""

from pathlib import Path

import pytest

from restaurant_recommender import __version__
from restaurant_recommender.settings import Settings


def test_package_imports_and_settings_construct(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    monkeypatch.chdir(tmp_path)
    assert __version__
    assert Settings().llm_mode.value == "disabled"
