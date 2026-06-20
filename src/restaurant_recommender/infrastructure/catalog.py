"""Parquet-backed in-memory implementation of the catalog repository."""

import difflib
import time
from collections import defaultdict
from collections.abc import Iterable
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import polars as pl
from pydantic import BaseModel, Field

from restaurant_recommender.domain.models import (
    CatalogMetadata,
    CatalogQuery,
    FilterStep,
    HardConstraints,
    Resolution,
    Restaurant,
)
from restaurant_recommender.ingestion.artifact import load_active, load_manifest, validate_artifact
from restaurant_recommender.ingestion.parsing import normalize_key


class VocabularyAliases(BaseModel):
    """Versioned exact-alias map for confirmed catalog vocabulary."""

    version: str
    locations: dict[str, str] = Field(default_factory=dict)
    cuisines: dict[str, str] = Field(default_factory=dict)
    restaurant_types: dict[str, str] = Field(default_factory=dict)


def load_aliases(path: Path) -> VocabularyAliases:
    """Load optional vocabulary aliases."""
    if not path.exists():
        return VocabularyAliases(version="none")
    return VocabularyAliases.model_validate_json(path.read_text(encoding="utf-8"))


def _tuple(value: Any) -> tuple[str, ...]:
    if value is None:
        return ()
    if isinstance(value, list | tuple):
        return tuple(str(item) for item in value)
    return (str(value),)


class ParquetRestaurantCatalog:
    """Validated Parquet catalog with in-memory indexes for Phase 3."""

    def __init__(
        self,
        *,
        restaurants: tuple[Restaurant, ...],
        metadata: CatalogMetadata,
        aliases: VocabularyAliases,
    ) -> None:
        self._restaurants = restaurants
        self._metadata = metadata
        self._aliases = aliases
        self._by_id = {restaurant.id: restaurant for restaurant in restaurants}
        self._locations = self._display_index(
            (restaurant.normalized_location, restaurant.location) for restaurant in restaurants
        )
        self._cuisines = self._display_index(
            (key, display)
            for restaurant in restaurants
            for key, display in zip(
                restaurant.normalized_cuisines, restaurant.cuisines, strict=False
            )
        )
        self._types = self._display_index(
            (normalize_key(value), value)
            for restaurant in restaurants
            for value in restaurant.restaurant_types
        )
        self._cuisine_by_location: dict[str, set[str]] = defaultdict(set)
        for restaurant in restaurants:
            for key in restaurant.normalized_cuisines:
                self._cuisine_by_location[restaurant.normalized_location].add(key)
        self._alias_indexes = {
            "locations": self._normalized_aliases(aliases.locations, self._locations),
            "cuisines": self._normalized_aliases(aliases.cuisines, self._cuisines),
            "restaurant_types": self._normalized_aliases(aliases.restaurant_types, self._types),
        }

    @classmethod
    def from_active_pointer(
        cls,
        active_pointer: Path,
        aliases_path: Path,
    ) -> "ParquetRestaurantCatalog":
        """Load, validate, and index the active artifact."""
        started = time.perf_counter()
        active = load_active(active_pointer)
        manifest_path = active_pointer.parent / active.manifest_file
        validation = validate_artifact(manifest_path)
        if not validation.valid:
            details = "; ".join(validation.errors)
            raise ValueError(f"active artifact is invalid: {details}")
        manifest = load_manifest(manifest_path)
        artifact_path = active_pointer.parent / active.artifact_file
        frame = pl.read_parquet(artifact_path)
        rows = []
        for row in frame.iter_rows(named=True):
            row["cuisines"] = _tuple(row["cuisines"])
            row["normalized_cuisines"] = _tuple(row["normalized_cuisines"])
            row["restaurant_types"] = _tuple(row["restaurant_types"])
            row["popular_dishes"] = _tuple(row["popular_dishes"])
            row["conflict_fields"] = _tuple(row["conflict_fields"])
            rows.append(Restaurant.model_validate(row))
        ratings = [restaurant.rating for restaurant in rows if restaurant.rating is not None]
        votes = sorted(restaurant.votes for restaurant in rows)
        p95_index = int((len(votes) - 1) * 0.95) if votes else 0
        metadata = CatalogMetadata(
            artifact_version=manifest.artifact_version,
            artifact_schema_version=manifest.artifact_schema_version,
            source_dataset_id=manifest.source_dataset_id,
            served_restaurants=len(rows),
            loaded_at_utc=datetime.now(UTC),
            load_duration_seconds=time.perf_counter() - started,
            estimated_memory_bytes=int(frame.estimated_size()),
            mean_rating=sum(ratings) / len(ratings) if ratings else 0,
            p95_votes=votes[p95_index] if votes else 0,
            alias_version=load_aliases(aliases_path).version,
        )
        return cls(
            restaurants=tuple(rows),
            metadata=metadata,
            aliases=load_aliases(aliases_path),
        )

    @staticmethod
    def _display_index(pairs: Iterable[tuple[object | None, object | None]]) -> dict[str, str]:
        result: dict[str, str] = {}
        for key, display in pairs:
            if key is not None and display is not None:
                result.setdefault(str(key), str(display))
        return dict(sorted(result.items(), key=lambda item: item[1].casefold()))

    @staticmethod
    def _normalized_aliases(raw: dict[str, str], canonical: dict[str, str]) -> dict[str, str]:
        aliases: dict[str, str] = {}
        display_to_key = {display.casefold(): key for key, display in canonical.items()}
        for alias, target in raw.items():
            alias_key = normalize_key(alias)
            target_key = normalize_key(target)
            key = target_key if target_key in canonical else display_to_key.get(target.casefold())
            if alias_key is not None and key is not None:
                aliases[alias_key] = key
        return aliases

    def metadata(self) -> CatalogMetadata:
        return self._metadata

    def locations(self) -> list[str]:
        return sorted(self._locations.values(), key=str.casefold)

    def cuisines(self, location: str | None = None) -> list[str]:
        if location is None:
            keys = set(self._cuisines)
        else:
            resolution = self.resolve_location(location)
            keys = (
                self._cuisine_by_location.get(resolution.normalized_value or "", set())
                if resolution.resolved
                else set()
            )
        return sorted((self._cuisines[key] for key in keys), key=str.casefold)

    def restaurant_types(self) -> list[str]:
        return sorted(self._types.values(), key=str.casefold)

    def resolve_location(self, value: str) -> Resolution:
        return self._resolve(value, self._locations, self._alias_indexes["locations"])

    def resolve_cuisines(self, values: list[str]) -> list[Resolution]:
        return [
            self._resolve(value, self._cuisines, self._alias_indexes["cuisines"])
            for value in values
        ]

    def resolve_restaurant_types(self, values: list[str]) -> list[Resolution]:
        return [
            self._resolve(value, self._types, self._alias_indexes["restaurant_types"])
            for value in values
        ]

    def _resolve(
        self,
        value: str,
        vocabulary: dict[str, str],
        aliases: dict[str, str],
    ) -> Resolution:
        key = normalize_key(value)
        if key is not None and key in vocabulary:
            return Resolution(
                input_value=value,
                resolved=True,
                canonical_value=vocabulary[key],
                normalized_value=key,
                matched_by="exact",
            )
        if key is not None and key in aliases:
            target = aliases[key]
            return Resolution(
                input_value=value,
                resolved=True,
                canonical_value=vocabulary[target],
                normalized_value=target,
                matched_by="alias",
            )
        close_keys = difflib.get_close_matches(key or "", list(vocabulary), n=5, cutoff=0.55)
        return Resolution(
            input_value=value,
            resolved=False,
            canonical_value=None,
            normalized_value=None,
            matched_by="unknown",
            suggestions=tuple(vocabulary[item] for item in close_keys),
        )

    def query(self, constraints: HardConstraints) -> CatalogQuery:
        restaurants = list(self._restaurants)
        trace = [FilterStep(stage="all", count=len(restaurants))]

        restaurants = [
            restaurant
            for restaurant in restaurants
            if restaurant.normalized_location == constraints.normalized_location
        ]
        trace.append(FilterStep(stage="location", count=len(restaurants)))

        requested_cuisines = set(constraints.normalized_cuisines)
        restaurants = [
            restaurant
            for restaurant in restaurants
            if requested_cuisines.intersection(restaurant.normalized_cuisines)
        ]
        trace.append(FilterStep(stage="cuisine", count=len(restaurants)))

        restaurants = [
            restaurant
            for restaurant in restaurants
            if restaurant.cost_for_two_inr is not None
            and restaurant.cost_for_two_inr <= constraints.max_cost_for_two_inr
        ]
        trace.append(FilterStep(stage="budget", count=len(restaurants)))

        if constraints.min_rating is not None:
            restaurants = [
                restaurant
                for restaurant in restaurants
                if restaurant.rating is not None and restaurant.rating >= constraints.min_rating
            ]
        trace.append(FilterStep(stage="rating", count=len(restaurants)))

        if constraints.online_order is not None:
            restaurants = [
                restaurant
                for restaurant in restaurants
                if restaurant.online_order is constraints.online_order
            ]
        trace.append(FilterStep(stage="online_order", count=len(restaurants)))

        if constraints.book_table is not None:
            restaurants = [
                restaurant
                for restaurant in restaurants
                if restaurant.book_table is constraints.book_table
            ]
        trace.append(FilterStep(stage="book_table", count=len(restaurants)))

        requested_types = set(constraints.normalized_restaurant_types)
        if requested_types:
            restaurants = [
                restaurant
                for restaurant in restaurants
                if requested_types.intersection(
                    normalize_key(value) or "" for value in restaurant.restaurant_types
                )
            ]
        trace.append(FilterStep(stage="restaurant_type", count=len(restaurants)))

        return CatalogQuery(
            restaurants=tuple(sorted(restaurants, key=lambda restaurant: restaurant.id)),
            trace=tuple(trace),
        )

    def get(self, restaurant_id: str) -> Restaurant | None:
        return self._by_id.get(restaurant_id)
