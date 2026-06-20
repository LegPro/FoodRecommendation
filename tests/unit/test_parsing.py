"""Executable examples for Phase 1 parsing rules."""

import pytest

from restaurant_recommender.ingestion.parsing import (
    normalize_key,
    normalize_text,
    normalized_tokens,
    parse_boolean,
    parse_cost,
    parse_rating,
    parse_votes,
    split_list,
)


@pytest.mark.parametrize(
    ("raw", "expected"),
    [("4.1/5", 4.1), ("4.1 /5", 4.1), ("5", 5.0), (" NEW ", None), ("-", None), (None, None)],
)
def test_parse_rating(raw: str | None, expected: float | None) -> None:
    assert parse_rating(raw) == expected


@pytest.mark.parametrize("raw", ["5.1/5", "broken", "4/10", "-1/5"])
def test_parse_rating_rejects_invalid_values(raw: str) -> None:
    with pytest.raises(ValueError):
        parse_rating(raw)


@pytest.mark.parametrize(
    ("raw", "expected"),
    [("1,200", 1200), ("INR 800", 800), ("₹500", 500), ("", None), (None, None)],
)
def test_parse_cost(raw: str | None, expected: int | None) -> None:
    assert parse_cost(raw) == expected


@pytest.mark.parametrize("raw", ["800-1000", "-50", "free", "1.5"])
def test_parse_cost_rejects_ambiguous_or_invalid_values(raw: str) -> None:
    with pytest.raises(ValueError):
        parse_cost(raw)


def test_parse_votes_and_boolean() -> None:
    assert parse_votes("100") == 100
    assert parse_votes("") is None
    assert parse_boolean("YES") is True
    assert parse_boolean(" no ") is False
    assert parse_boolean(None) is None
    with pytest.raises(ValueError):
        parse_votes("1.5")
    with pytest.raises(ValueError):
        parse_boolean("maybe")


def test_text_and_list_normalization() -> None:
    assert normalize_text("  North\t Indian  ") == "North Indian"
    assert normalize_text("  ") is None
    assert normalize_key("Café & Bar") == "café bar"
    assert split_list("Italian, Cafe, italian, , Desserts") == ("Italian", "Cafe", "Desserts")
    assert split_list(None) == ()
    assert normalized_tokens(("North Indian", "Café")) == ("north indian", "café")
