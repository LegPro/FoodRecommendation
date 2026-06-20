"""Tests for Phase 2 staging normalization and identity semantics."""

import csv
from pathlib import Path

from restaurant_recommender.ingestion.normalize import (
    RowRejected,
    canonicalize_url,
    identity_key,
    normalize_csv,
    normalize_row,
)

FIXTURE = Path(__file__).parents[1] / "fixtures" / "zomato_sample.csv"


def test_canonical_url_and_identity_are_branch_safe() -> None:
    canonical = canonicalize_url("https://Example.test/place/?context=abc#menu")
    assert canonical == "https://example.test/place"
    assert canonicalize_url("not a url") is None

    first = identity_key(
        canonical_url=canonical,
        normalized_name="alpha",
        normalized_address="1 road",
        normalized_location="indiranagar",
        normalized_phone="111",
    )
    other_branch = identity_key(
        canonical_url=canonical,
        normalized_name="alpha",
        normalized_address="1 road",
        normalized_location="domlur",
        normalized_phone="111",
    )
    assert first != other_branch


def test_identity_fallback_hierarchy() -> None:
    assert identity_key(
        canonical_url=None,
        normalized_name="alpha",
        normalized_address="1 road",
        normalized_location="indiranagar",
        normalized_phone="111",
    ).startswith("name_address|")
    assert identity_key(
        canonical_url=None,
        normalized_name="alpha",
        normalized_address=None,
        normalized_location="indiranagar",
        normalized_phone="111",
    ).startswith("name_phone|")
    assert (
        identity_key(
            canonical_url=None,
            normalized_name="alpha",
            normalized_address=None,
            normalized_location="indiranagar",
            normalized_phone=None,
        )
        == "name_location|alpha|indiranagar"
    )


def test_normalize_csv_rejects_unsafe_rows_without_sensitive_output() -> None:
    staged, report, raw_rows = normalize_csv(FIXTURE)

    assert raw_rows == 4
    assert len(staged) == 3
    assert report.total_rejected == 1
    assert report.reasons == {"invalid_scalar": 1}
    assert staged[0].source_url == "https://example.test/a"
    assert staged[0].cost_for_two_inr == 1200
    assert staged[0].normalized_cuisines == ("italian", "cafe")
    assert not hasattr(staged[0], "phone")


def test_required_values_are_rejected() -> None:
    row = {
        "name": "Alpha",
        "location": "Indiranagar",
        "cuisines": "Italian",
        "votes": "1",
    }
    for field, reason in (
        ("name", "missing_name"),
        ("location", "missing_location"),
        ("cuisines", "missing_cuisines"),
        ("votes", "missing_votes"),
    ):
        changed = dict(row)
        changed[field] = ""
        try:
            normalize_row(changed, 2)
        except RowRejected as error:
            assert error.reason == reason
        else:  # pragma: no cover - explicit failure message is clearer than pytest.raises here.
            raise AssertionError(f"{field} was not rejected")


def test_fixture_header_remains_expected() -> None:
    with FIXTURE.open(encoding="utf-8", newline="") as source:
        assert len(next(csv.reader(source))) == 17
