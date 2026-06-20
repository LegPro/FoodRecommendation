"""Pure parsing and normalization rules discovered from the source dataset."""

import re
import unicodedata
from collections.abc import Iterable

_MISSING_TOKENS = {"", "-", "new", "n/a", "na", "null", "none"}
_WHITESPACE = re.compile(r"\s+")
_NON_WORD = re.compile(r"[^\w]+", flags=re.UNICODE)
_RATING = re.compile(r"^(?P<rating>\d(?:\.\d+)?)\s*(?:/\s*5)?$")
_INTEGER = re.compile(r"^\d+$")


def normalize_text(value: str | None) -> str | None:
    """Return display-safe normalized text while preserving meaningful punctuation."""
    if value is None:
        return None
    normalized = _WHITESPACE.sub(" ", unicodedata.normalize("NFKC", value)).strip()
    return normalized or None


def normalize_key(value: str | None) -> str | None:
    """Return a conservative canonical key for matching and duplicate analysis."""
    normalized = normalize_text(value)
    if normalized is None:
        return None
    key = _WHITESPACE.sub(" ", _NON_WORD.sub(" ", normalized.casefold())).strip()
    return key or None


def _is_missing(value: str | None) -> bool:
    normalized = normalize_text(value)
    return normalized is None or normalized.casefold() in _MISSING_TOKENS


def parse_rating(value: str | None) -> float | None:
    """Parse ratings such as `4.1/5`; known missing markers become `None`."""
    if _is_missing(value):
        return None
    normalized = normalize_text(value)
    assert normalized is not None
    match = _RATING.fullmatch(normalized)
    if match is None:
        raise ValueError("unsupported rating format")
    rating = float(match.group("rating"))
    if not 0 <= rating <= 5:
        raise ValueError("rating outside 0 to 5")
    return rating


def parse_votes(value: str | None) -> int | None:
    """Parse a non-negative integer vote count."""
    if _is_missing(value):
        return None
    normalized = normalize_text(value)
    assert normalized is not None
    if _INTEGER.fullmatch(normalized) is None:
        raise ValueError("votes must be a non-negative integer")
    return int(normalized)


def parse_cost(value: str | None) -> int | None:
    """Parse approximate INR cost for two from accepted scalar formats."""
    if _is_missing(value):
        return None
    normalized = normalize_text(value)
    assert normalized is not None
    cleaned = (
        normalized.casefold().replace("inr", "").replace("\u20b9", "").replace(",", "").strip()
    )
    if _INTEGER.fullmatch(cleaned) is None:
        raise ValueError("cost must be a non-negative scalar integer")
    return int(cleaned)


def parse_boolean(value: str | None) -> bool | None:
    """Parse source yes/no values as a tri-state boolean."""
    if _is_missing(value):
        return None
    normalized = normalize_text(value)
    assert normalized is not None
    token = normalized.casefold()
    if token == "yes":
        return True
    if token == "no":
        return False
    raise ValueError("boolean must be yes, no, or missing")


def split_list(value: str | None) -> tuple[str, ...]:
    """Split comma-separated source fields, dropping empty and duplicate tokens."""
    normalized = normalize_text(value)
    if normalized is None:
        return ()
    seen: set[str] = set()
    result: list[str] = []
    for raw_token in normalized.split(","):
        token = normalize_text(raw_token)
        key = normalize_key(token)
        if token is not None and key is not None and key not in seen:
            seen.add(key)
            result.append(token)
    return tuple(result)


def normalized_tokens(values: Iterable[str]) -> tuple[str, ...]:
    """Normalize an existing token sequence for matching."""
    return tuple(key for value in values if (key := normalize_key(value)) is not None)
