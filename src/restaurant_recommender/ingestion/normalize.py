"""Normalize source rows into validated staging records."""

from collections import Counter, defaultdict
from collections.abc import Mapping
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit

import polars as pl

from restaurant_recommender.ingestion.models import RejectionReport, StagedRestaurant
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

NORMALIZATION_VERSION = "1.0"


class RowRejected(ValueError):
    """A source row cannot safely enter the serving artifact."""

    def __init__(self, reason: str) -> None:
        super().__init__(reason)
        self.reason = reason


def canonicalize_url(value: str | None) -> str | None:
    """Remove query/fragment context while retaining a branch-specific URL path."""
    normalized = normalize_text(value)
    if normalized is None:
        return None
    parts = urlsplit(normalized)
    if parts.scheme.casefold() not in {"http", "https"} or not parts.netloc:
        return None
    path = parts.path.rstrip("/") or "/"
    return urlunsplit((parts.scheme.casefold(), parts.netloc.casefold(), path, "", ""))


def identity_key(
    *,
    canonical_url: str | None,
    normalized_name: str,
    normalized_address: str | None,
    normalized_location: str,
    normalized_phone: str | None,
) -> str:
    """Derive a conservative branch identity using the accepted hierarchy."""
    if canonical_url is not None:
        return f"url|{canonical_url}|location|{normalized_location}"
    if normalized_address is not None:
        return f"name_address|{normalized_name}|{normalized_address}|location|{normalized_location}"
    if normalized_phone is not None:
        return f"name_phone|{normalized_name}|{normalized_phone}|location|{normalized_location}"
    return f"name_location|{normalized_name}|{normalized_location}"


def _string(value: object) -> str | None:
    return None if value is None else str(value)


def normalize_row(row: Mapping[str, object], source_row_number: int) -> StagedRestaurant:
    """Normalize one source row or reject it with a stable aggregate reason."""
    name = normalize_text(_string(row.get("name")))
    location = normalize_text(_string(row.get("location")))
    if name is None:
        raise RowRejected("missing_name")
    if location is None:
        raise RowRejected("missing_location")
    normalized_name = normalize_key(name)
    normalized_location = normalize_key(location)
    assert normalized_name is not None
    assert normalized_location is not None

    cuisines = split_list(_string(row.get("cuisines")))
    normalized_cuisines = normalized_tokens(cuisines)
    if not normalized_cuisines:
        raise RowRejected("missing_cuisines")

    try:
        votes = parse_votes(_string(row.get("votes")))
        rating = parse_rating(_string(row.get("rate")))
        cost = parse_cost(_string(row.get("approx_cost(for two people)")))
        online_order = parse_boolean(_string(row.get("online_order")))
        book_table = parse_boolean(_string(row.get("book_table")))
    except ValueError as error:
        raise RowRejected("invalid_scalar") from error
    if votes is None:
        raise RowRejected("missing_votes")

    address = normalize_text(_string(row.get("address")))
    normalized_address = normalize_key(address)
    canonical_url = canonicalize_url(_string(row.get("url")))
    normalized_phone = normalize_key(_string(row.get("phone")))
    restaurant_types = split_list(_string(row.get("rest_type")))
    return StagedRestaurant(
        source_row_number=source_row_number,
        identity_key=identity_key(
            canonical_url=canonical_url,
            normalized_name=normalized_name,
            normalized_address=normalized_address,
            normalized_location=normalized_location,
            normalized_phone=normalized_phone,
        ),
        name=name,
        normalized_name=normalized_name,
        address=address,
        normalized_address=normalized_address,
        location=location,
        normalized_location=normalized_location,
        listing_area=normalize_text(_string(row.get("listed_in(city)"))),
        cuisines=cuisines,
        normalized_cuisines=normalized_cuisines,
        restaurant_types=restaurant_types,
        rating=rating,
        votes=votes,
        cost_for_two_inr=cost,
        online_order=online_order,
        book_table=book_table,
        popular_dishes=split_list(_string(row.get("dish_liked"))),
        source_url=canonical_url,
    )


def normalize_csv(path: Path) -> tuple[list[StagedRestaurant], RejectionReport, int]:
    """Load and normalize a complete CSV with aggregate rejection reporting."""
    frame = pl.read_csv(path, infer_schema=False, encoding="utf8", truncate_ragged_lines=False)
    staged: list[StagedRestaurant] = []
    reasons: Counter[str] = Counter()
    samples: defaultdict[str, list[int]] = defaultdict(list)
    for row_number, row in enumerate(frame.iter_rows(named=True), start=2):
        try:
            staged.append(normalize_row(row, row_number))
        except RowRejected as error:
            reasons[error.reason] += 1
            if len(samples[error.reason]) < 10:
                samples[error.reason].append(row_number)
    report = RejectionReport(
        total_rejected=sum(reasons.values()),
        reasons=dict(sorted(reasons.items())),
        sampled_row_numbers={key: tuple(values) for key, values in sorted(samples.items())},
    )
    return staged, report, frame.height
