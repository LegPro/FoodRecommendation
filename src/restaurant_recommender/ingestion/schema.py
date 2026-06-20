"""Source-to-domain field mapping accepted during Phase 1."""

from dataclasses import dataclass
from enum import StrEnum


class FieldDisposition(StrEnum):
    """How a source field participates in the serving model."""

    REQUIRED = "required"
    OPTIONAL = "optional"
    EXCLUDED = "excluded"
    DEFERRED = "deferred"


@dataclass(frozen=True, slots=True)
class FieldMapping:
    """Mapping and policy for one source field."""

    source: str
    target: str | None
    disposition: FieldDisposition
    rationale: str


FIELD_MAPPINGS: tuple[FieldMapping, ...] = (
    FieldMapping(
        "url", "source_url", FieldDisposition.OPTIONAL, "Provenance and strongest duplicate key."
    ),
    FieldMapping(
        "address", "address", FieldDisposition.OPTIONAL, "Display and duplicate evidence."
    ),
    FieldMapping("name", "name", FieldDisposition.REQUIRED, "Restaurant identity and display."),
    FieldMapping("online_order", "online_order", FieldDisposition.OPTIONAL, "Tri-state amenity."),
    FieldMapping("book_table", "book_table", FieldDisposition.OPTIONAL, "Tri-state amenity."),
    FieldMapping("rate", "rating", FieldDisposition.OPTIONAL, "Parsed numeric ranking signal."),
    FieldMapping("votes", "votes", FieldDisposition.REQUIRED, "Rating confidence signal."),
    FieldMapping("phone", None, FieldDisposition.EXCLUDED, "Unnecessary personal/contact data."),
    FieldMapping(
        "location", "location", FieldDisposition.REQUIRED, "Authoritative hard-filter location."
    ),
    FieldMapping(
        "rest_type", "restaurant_types", FieldDisposition.OPTIONAL, "Filtering and soft scoring."
    ),
    FieldMapping(
        "dish_liked", "popular_dishes", FieldDisposition.OPTIONAL, "Bounded explanation evidence."
    ),
    FieldMapping(
        "cuisines", "cuisines", FieldDisposition.REQUIRED, "Authoritative cuisine filter."
    ),
    FieldMapping(
        "approx_cost(for two people)",
        "cost_for_two_inr",
        FieldDisposition.OPTIONAL,
        "Parsed budget constraint; unknown never satisfies a maximum.",
    ),
    FieldMapping(
        "reviews_list", None, FieldDisposition.DEFERRED, "Large untrusted text excluded by default."
    ),
    FieldMapping(
        "menu_item", None, FieldDisposition.DEFERRED, "Large sparse text excluded by default."
    ),
    FieldMapping(
        "listed_in(type)",
        None,
        FieldDisposition.EXCLUDED,
        "Listing category is not restaurant type.",
    ),
    FieldMapping(
        "listed_in(city)",
        "listing_area",
        FieldDisposition.OPTIONAL,
        "Display metadata; never silently substitutes for location.",
    ),
)


def required_source_columns() -> frozenset[str]:
    """Return source columns required to construct the serving model."""
    return frozenset(
        mapping.source
        for mapping in FIELD_MAPPINGS
        if mapping.disposition is FieldDisposition.REQUIRED
    )
