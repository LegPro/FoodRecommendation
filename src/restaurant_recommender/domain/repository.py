"""Domain repository protocol for the restaurant catalog."""

from typing import Protocol

from restaurant_recommender.domain.models import (
    CatalogMetadata,
    CatalogQuery,
    HardConstraints,
    Resolution,
    Restaurant,
)


class RestaurantCatalog(Protocol):
    """Read-only catalog interface consumed by application policies."""

    def metadata(self) -> CatalogMetadata: ...

    def locations(self) -> list[str]: ...

    def cuisines(self, location: str | None = None) -> list[str]: ...

    def restaurant_types(self) -> list[str]: ...

    def resolve_location(self, value: str) -> Resolution: ...

    def resolve_cuisines(self, values: list[str]) -> list[Resolution]: ...

    def resolve_restaurant_types(self, values: list[str]) -> list[Resolution]: ...

    def query(self, constraints: HardConstraints) -> CatalogQuery: ...

    def get(self, restaurant_id: str) -> Restaurant | None: ...
