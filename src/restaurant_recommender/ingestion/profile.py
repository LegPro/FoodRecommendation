"""Read-only, privacy-conscious profiling for the restaurant CSV."""

import math
import time
from collections import Counter, defaultdict
from collections.abc import Callable, Iterable
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit

import polars as pl
from pydantic import BaseModel

from restaurant_recommender.ingestion.parsing import (
    normalize_key,
    normalize_text,
    parse_boolean,
    parse_cost,
    parse_rating,
    parse_votes,
    split_list,
)
from restaurant_recommender.ingestion.schema import FIELD_MAPPINGS
from restaurant_recommender.ingestion.source import DatasetSource


class ColumnProfile(BaseModel):
    """Safe aggregate statistics for one source column."""

    name: str
    observed_dtype: str
    missing_count: int
    missing_ratio: float
    unique_count: int


class ParsedFieldProfile(BaseModel):
    """Parse outcomes and safe numerical summaries."""

    valid_count: int
    missing_count: int
    invalid_count: int
    invalid_ratio: float
    invalid_examples: tuple[str, ...]
    minimum: float | None = None
    median: float | None = None
    p95: float | None = None
    maximum: float | None = None


class TextSizeProfile(BaseModel):
    """Text-size aggregates that never expose source content."""

    non_empty_count: int
    median_characters: float
    p95_characters: float
    maximum_characters: int


class DuplicateProfile(BaseModel):
    """Duplicate evidence before the Phase 2 merge policy is applied."""

    exact_duplicate_rows: int
    canonical_url_duplicate_groups: int
    canonical_url_rows_in_groups: int
    name_address_duplicate_groups: int
    name_address_rows_in_groups: int
    name_location_duplicate_groups: int
    name_location_rows_in_groups: int
    names_spanning_multiple_locations: int


class ProcessingMetrics(BaseModel):
    """Resource evidence for the processing-library decision."""

    library: str
    library_version: str
    read_seconds: float
    profile_seconds: float
    dataframe_estimated_megabytes: float


class DatasetProfile(BaseModel):
    """Complete sanitized Phase 1 dataset profile."""

    profile_version: str = "1.0"
    dataset_id: str
    source_revision: str
    source_sha256: str
    rows: int
    columns: int
    column_names: tuple[str, ...]
    schema_matches_expected: bool
    missing_expected_columns: tuple[str, ...]
    unexpected_columns: tuple[str, ...]
    column_profiles: tuple[ColumnProfile, ...]
    parsed_fields: dict[str, ParsedFieldProfile]
    unique_locations: int
    unique_listing_areas: int
    unique_cuisines: int
    unique_restaurant_types: int
    unique_restaurant_names: int
    duplicate_profile: DuplicateProfile
    text_sizes: dict[str, TextSizeProfile]
    source_field_mapping: tuple[dict[str, str | None], ...]
    sensitive_fields_profiled_as_content: tuple[str, ...] = ()
    processing: ProcessingMetrics
    warnings: tuple[str, ...]


Parser = Callable[[str | None], object | None]


def _quantile(values: list[float], fraction: float) -> float | None:
    if not values:
        return None
    ordered = sorted(values)
    index = min(len(ordered) - 1, math.ceil(fraction * len(ordered)) - 1)
    return ordered[max(0, index)]


def _profile_parser(values: Iterable[str | None], parser: Parser) -> ParsedFieldProfile:
    valid: list[float] = []
    missing = 0
    invalid = 0
    examples: list[str] = []
    total = 0
    for value in values:
        total += 1
        try:
            parsed = parser(value)
        except ValueError:
            invalid += 1
            safe = normalize_text(value)
            if safe is not None and safe not in examples and len(examples) < 10:
                examples.append(safe[:100])
            continue
        if parsed is None:
            missing += 1
        elif isinstance(parsed, bool):
            valid.append(float(parsed))
        elif isinstance(parsed, int | float):
            valid.append(float(parsed))
        else:
            raise TypeError("numeric and boolean parsers must return scalar values")
    return ParsedFieldProfile(
        valid_count=len(valid),
        missing_count=missing,
        invalid_count=invalid,
        invalid_ratio=invalid / total if total else 0.0,
        invalid_examples=tuple(examples),
        minimum=min(valid) if valid else None,
        median=_quantile(valid, 0.5),
        p95=_quantile(valid, 0.95),
        maximum=max(valid) if valid else None,
    )


def _missing_expression(column: str) -> pl.Expr:
    return pl.col(column).is_null() | (pl.col(column).str.strip_chars() == "")


def _counter_stats(counts: Iterable[int]) -> tuple[int, int]:
    groups = [count for count in counts if count > 1]
    return len(groups), sum(groups)


def _canonical_url(value: str | None) -> str | None:
    normalized = normalize_text(value)
    if normalized is None:
        return None
    parts = urlsplit(normalized)
    if not parts.scheme or not parts.netloc:
        return normalized.casefold()
    return urlunsplit(
        (parts.scheme.casefold(), parts.netloc.casefold(), parts.path.rstrip("/"), "", "")
    )


def _text_size(values: Iterable[str | None]) -> TextSizeProfile:
    lengths = [len(value) for value in values if value]
    return TextSizeProfile(
        non_empty_count=len(lengths),
        median_characters=_quantile([float(length) for length in lengths], 0.5) or 0.0,
        p95_characters=_quantile([float(length) for length in lengths], 0.95) or 0.0,
        maximum_characters=max(lengths, default=0),
    )


def profile_dataset(path: Path, source: DatasetSource) -> DatasetProfile:
    """Profile the complete CSV while excluding sensitive text content from output."""
    read_started = time.perf_counter()
    frame = pl.read_csv(path, infer_schema=False, encoding="utf8", truncate_ragged_lines=False)
    read_seconds = time.perf_counter() - read_started
    profile_started = time.perf_counter()

    columns = tuple(frame.columns)
    expected = set(source.expected_columns)
    actual = set(columns)
    row_count = frame.height
    missing_expected = tuple(sorted(expected - actual))
    if row_count == 0:
        raise ValueError("source dataset contains zero rows")
    if missing_expected:
        missing_names = ", ".join(missing_expected)
        raise ValueError(f"source schema is missing expected columns: {missing_names}")
    column_profiles = tuple(
        ColumnProfile(
            name=column,
            observed_dtype=str(frame.schema[column]),
            missing_count=int(frame.select(_missing_expression(column).sum()).item()),
            missing_ratio=float(frame.select(_missing_expression(column).mean()).item()),
            unique_count=frame.get_column(column).n_unique(),
        )
        for column in columns
    )

    parsed_fields = {
        "rating": _profile_parser(frame.get_column("rate").to_list(), parse_rating),
        "votes": _profile_parser(frame.get_column("votes").to_list(), parse_votes),
        "cost": _profile_parser(
            frame.get_column("approx_cost(for two people)").to_list(), parse_cost
        ),
        "online_order": _profile_parser(frame.get_column("online_order").to_list(), parse_boolean),
        "book_table": _profile_parser(frame.get_column("book_table").to_list(), parse_boolean),
    }

    cuisine_values = {
        token.casefold()
        for value in frame.get_column("cuisines").to_list()
        for token in split_list(value)
    }
    type_values = {
        token.casefold()
        for value in frame.get_column("rest_type").to_list()
        for token in split_list(value)
    }

    urls = frame.get_column("url").to_list()
    names = frame.get_column("name").to_list()
    addresses = frame.get_column("address").to_list()
    locations = frame.get_column("location").to_list()
    canonical_urls = Counter(_canonical_url(value) for value in urls)
    name_address = Counter(
        (normalize_key(name), normalize_key(address))
        for name, address in zip(names, addresses, strict=True)
    )
    name_location = Counter(
        (normalize_key(name), normalize_key(location))
        for name, location in zip(names, locations, strict=True)
    )
    locations_by_name: defaultdict[str, set[str]] = defaultdict(set)
    for name, location in zip(names, locations, strict=True):
        name_key = normalize_key(name)
        location_key = normalize_key(location)
        if name_key is not None and location_key is not None:
            locations_by_name[name_key].add(location_key)

    url_groups, url_rows = _counter_stats(canonical_urls.values())
    address_groups, address_rows = _counter_stats(name_address.values())
    location_groups, location_rows = _counter_stats(name_location.values())
    duplicate_profile = DuplicateProfile(
        exact_duplicate_rows=int(frame.is_duplicated().sum()),
        canonical_url_duplicate_groups=url_groups,
        canonical_url_rows_in_groups=url_rows,
        name_address_duplicate_groups=address_groups,
        name_address_rows_in_groups=address_rows,
        name_location_duplicate_groups=location_groups,
        name_location_rows_in_groups=location_rows,
        names_spanning_multiple_locations=sum(
            1 for values in locations_by_name.values() if len(values) > 1
        ),
    )

    warnings: list[str] = [
        "The source represents restaurant data available up to 2019-03-15 and is not current.",
        "The upstream license is restrictive/unclear; do not redistribute or use commercially "
        "without permission.",
        "Duplicate groups are evidence only; Phase 2 must merge conservatively to preserve "
        "chain branches.",
    ]
    if expected != actual:
        warnings.append("The source schema differs from the pinned expected schema.")

    mapping = tuple(
        {
            "source": item.source,
            "target": item.target,
            "disposition": item.disposition.value,
            "rationale": item.rationale,
        }
        for item in FIELD_MAPPINGS
    )
    profile_seconds = time.perf_counter() - profile_started
    return DatasetProfile(
        dataset_id=source.dataset_id,
        source_revision=source.revision,
        source_sha256=source.sha256,
        rows=row_count,
        columns=frame.width,
        column_names=columns,
        schema_matches_expected=expected == actual,
        missing_expected_columns=missing_expected,
        unexpected_columns=tuple(sorted(actual - expected)),
        column_profiles=column_profiles,
        parsed_fields=parsed_fields,
        unique_locations=frame.get_column("location").drop_nulls().n_unique(),
        unique_listing_areas=frame.get_column("listed_in(city)").drop_nulls().n_unique(),
        unique_cuisines=len(cuisine_values),
        unique_restaurant_types=len(type_values),
        unique_restaurant_names=frame.get_column("name").drop_nulls().n_unique(),
        duplicate_profile=duplicate_profile,
        text_sizes={
            "reviews_list": _text_size(frame.get_column("reviews_list").to_list()),
            "menu_item": _text_size(frame.get_column("menu_item").to_list()),
        },
        source_field_mapping=mapping,
        processing=ProcessingMetrics(
            library="polars",
            library_version=pl.__version__,
            read_seconds=round(read_seconds, 6),
            profile_seconds=round(profile_seconds, 6),
            dataframe_estimated_megabytes=round(frame.estimated_size("mb"), 3),
        ),
        warnings=tuple(warnings),
    )
