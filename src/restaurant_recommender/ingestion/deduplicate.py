"""Conservative branch-aware duplicate merging and stable ID generation."""

import hashlib
import statistics
from collections import Counter, defaultdict
from collections.abc import Callable, Iterable

from restaurant_recommender.ingestion.models import (
    DeduplicationReport,
    DuplicateExample,
    RestaurantRecord,
    StagedRestaurant,
)
from restaurant_recommender.ingestion.parsing import normalize_key

STABLE_ID_VERSION = "1.0"
DEDUPLICATION_VERSION = "1.0"

DigestFactory = Callable[[bytes], str]


def _sha256(value: bytes) -> str:
    return hashlib.sha256(value).hexdigest()


def stable_restaurant_id(identity: str, digest_factory: DigestFactory = _sha256) -> str:
    """Create an opaque deterministic ID from versioned canonical identity material."""
    material = f"restaurant-id|{STABLE_ID_VERSION}|{identity}".encode()
    return f"rst_{digest_factory(material)[:24]}"


def _mode[T](values: Iterable[T | None]) -> T | None:
    present = [value for value in values if value is not None]
    if not present:
        return None
    counts = Counter(present)
    maximum = max(counts.values())
    return sorted((value for value, count in counts.items() if count == maximum), key=str)[0]


def _union_tokens(groups: Iterable[tuple[str, ...]]) -> tuple[str, ...]:
    display_by_key: defaultdict[str, list[str]] = defaultdict(list)
    for values in groups:
        for value in values:
            key = normalize_key(value)
            if key is not None:
                display_by_key[key].append(value)
    return tuple(_mode(display_by_key[key]) or key for key in sorted(display_by_key))


def _normalized(values: tuple[str, ...]) -> tuple[str, ...]:
    return tuple(key for value in values if (key := normalize_key(value)) is not None)


def _has_conflict(values: Iterable[object | None]) -> bool:
    return len({value for value in values if value is not None}) > 1


def _rating_for_group(group: list[StagedRestaurant]) -> float | None:
    rated = [record for record in group if record.rating is not None]
    if not rated:
        return None
    maximum_votes = max(record.votes for record in rated)
    return _mode(record.rating for record in rated if record.votes == maximum_votes)


def _merge_group(identity: str, group: list[StagedRestaurant]) -> RestaurantRecord:
    names = [record.name for record in group]
    addresses = [record.address for record in group]
    locations = [record.location for record in group]
    listing_areas = [record.listing_area for record in group]
    costs = [record.cost_for_two_inr for record in group if record.cost_for_two_inr is not None]
    cuisines = _union_tokens(record.cuisines for record in group)
    restaurant_types = _union_tokens(record.restaurant_types for record in group)
    popular_dishes = _union_tokens(record.popular_dishes for record in group)
    conflict_checks: dict[str, Iterable[object | None]] = {
        "name": names,
        "address": addresses,
        "location": locations,
        "listing_area": listing_areas,
        "rating": [record.rating for record in group],
        "votes": [record.votes for record in group],
        "cost_for_two_inr": [record.cost_for_two_inr for record in group],
        "online_order": [record.online_order for record in group],
        "book_table": [record.book_table for record in group],
        "cuisines": [record.normalized_cuisines for record in group],
        "restaurant_types": [_normalized(record.restaurant_types) for record in group],
        "popular_dishes": [_normalized(record.popular_dishes) for record in group],
    }
    conflicts = tuple(
        field for field in sorted(conflict_checks) if _has_conflict(conflict_checks[field])
    )
    name = _mode(names)
    location = _mode(locations)
    assert name is not None
    assert location is not None
    return RestaurantRecord(
        id=stable_restaurant_id(identity),
        name=name,
        normalized_name=normalize_key(name) or group[0].normalized_name,
        address=_mode(addresses),
        location=location,
        normalized_location=normalize_key(location) or group[0].normalized_location,
        listing_area=_mode(listing_areas),
        cuisines=cuisines,
        normalized_cuisines=_normalized(cuisines),
        restaurant_types=restaurant_types,
        rating=_rating_for_group(group),
        votes=max(record.votes for record in group),
        cost_for_two_inr=statistics.median_low(costs) if costs else None,
        online_order=_mode(record.online_order for record in group),
        book_table=_mode(record.book_table for record in group),
        popular_dishes=popular_dishes,
        source_url=_mode(record.source_url for record in group),
        source_row_count=len(group),
        conflict_fields=conflicts,
    )


def deduplicate(
    staged: Iterable[StagedRestaurant],
    *,
    id_factory: Callable[[str], str] = stable_restaurant_id,
) -> tuple[list[RestaurantRecord], DeduplicationReport]:
    """Merge only records sharing a canonical branch identity."""
    grouped: defaultdict[str, list[StagedRestaurant]] = defaultdict(list)
    for record in staged:
        grouped[record.identity_key].append(record)

    records: list[RestaurantRecord] = []
    identity_by_id: dict[str, str] = {}
    for identity in sorted(grouped):
        merged = _merge_group(identity, grouped[identity])
        restaurant_id = id_factory(identity)
        existing_identity = identity_by_id.get(restaurant_id)
        if existing_identity is not None and existing_identity != identity:
            raise ValueError(f"stable restaurant ID collision: {restaurant_id}")
        identity_by_id[restaurant_id] = identity
        if restaurant_id != merged.id:
            merged = merged.model_copy(update={"id": restaurant_id})
        records.append(merged)
    records.sort(key=lambda record: record.id)

    duplicate_records = [record for record in records if record.source_row_count > 1]
    histogram = Counter(
        "1" if record.source_row_count == 1 else _size_bucket(record.source_row_count)
        for record in records
    )
    conflicts = Counter(field for record in records for field in record.conflict_fields)
    largest = sorted(
        duplicate_records,
        key=lambda record: (-record.source_row_count, record.id),
    )[:20]
    report = DeduplicationReport(
        identity_groups=len(records),
        duplicate_groups=len(duplicate_records),
        rows_in_duplicate_groups=sum(record.source_row_count for record in duplicate_records),
        maximum_group_size=max((record.source_row_count for record in records), default=0),
        group_size_histogram=dict(sorted(histogram.items())),
        conflict_counts=dict(sorted(conflicts.items())),
        largest_groups=tuple(
            DuplicateExample(
                restaurant_id=record.id,
                name=record.name,
                location=record.location,
                source_row_count=record.source_row_count,
                conflict_fields=record.conflict_fields,
            )
            for record in largest
        ),
    )
    return records, report


def _size_bucket(size: int) -> str:
    if size <= 5:
        return "2-5"
    if size <= 10:
        return "6-10"
    if size <= 20:
        return "11-20"
    return "21+"
