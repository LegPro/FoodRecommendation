"""Tests for the accepted source field mapping."""

from restaurant_recommender.ingestion.schema import (
    FIELD_MAPPINGS,
    FieldDisposition,
    required_source_columns,
)


def test_required_columns_and_sensitive_exclusions() -> None:
    required = required_source_columns()
    assert {"name", "location", "cuisines", "votes"} <= required

    mappings = {mapping.source: mapping for mapping in FIELD_MAPPINGS}
    assert mappings["phone"].disposition is FieldDisposition.EXCLUDED
    assert mappings["reviews_list"].disposition is FieldDisposition.DEFERRED
    assert mappings["menu_item"].target is None
    assert mappings["listed_in(city)"].target == "listing_area"
