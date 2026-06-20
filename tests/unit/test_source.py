"""Tests for pinned source metadata and checksum verification."""

import hashlib
import json
from pathlib import Path

import httpx
import pytest

from restaurant_recommender.ingestion.source import (
    DatasetSource,
    acquire_source,
    load_source,
    verify_source,
    write_json,
)


def source_for(payload: bytes) -> DatasetSource:
    return DatasetSource(
        dataset_id="owner/dataset",
        revision="a" * 40,
        filename="sample.csv",
        download_url="https://example.test/sample.csv",
        size_bytes=len(payload),
        sha256=hashlib.sha256(payload).hexdigest(),
        upstream_dataset="owner/upstream",
        upstream_version="1",
        data_as_of="2019-03-15",
        expected_columns=("name",),
    )


def test_source_round_trip_and_verification(tmp_path: Path) -> None:
    payload = b"name\nAlpha\n"
    source = source_for(payload)
    config = tmp_path / "source.json"
    config.write_text(source.model_dump_json(), encoding="utf-8")
    data = tmp_path / "sample.csv"
    data.write_bytes(payload)

    loaded = load_source(config)
    result = verify_source(loaded, data)

    assert result.valid is True
    assert result.actual_sha256 == source.sha256


def test_missing_and_corrupt_sources_fail_verification(tmp_path: Path) -> None:
    source = source_for(b"expected")
    missing = verify_source(source, tmp_path / "missing.csv")
    assert missing.exists is False
    assert missing.valid is False

    corrupt = tmp_path / "corrupt.csv"
    corrupt.write_bytes(b"different")
    assert verify_source(source, corrupt).valid is False


def test_write_json_creates_stable_json(tmp_path: Path) -> None:
    source = source_for(b"content")
    output = tmp_path / "nested" / "source.json"

    write_json(source, output)

    assert json.loads(output.read_text(encoding="utf-8"))["dataset_id"] == "owner/dataset"


def test_acquire_source_verifies_and_publishes_atomically(tmp_path: Path) -> None:
    payload = b"name\nAlpha\n"
    source = source_for(payload)
    client = httpx.Client(
        transport=httpx.MockTransport(lambda request: httpx.Response(200, content=payload))
    )
    destination = tmp_path / "source.csv"

    result = acquire_source(source, destination, client=client)

    assert result.valid is True
    assert destination.read_bytes() == payload
    assert not destination.with_suffix(".csv.part").exists()
    client.close()


def test_acquire_source_preserves_existing_file_on_bad_download(tmp_path: Path) -> None:
    source = source_for(b"expected")
    destination = tmp_path / "source.csv"
    destination.write_bytes(b"existing-invalid")
    client = httpx.Client(
        transport=httpx.MockTransport(lambda request: httpx.Response(200, content=b"wrong"))
    )

    with pytest.raises(ValueError):
        acquire_source(source, destination, overwrite=True, client=client)

    assert destination.read_bytes() == b"existing-invalid"
    assert not destination.with_suffix(".csv.part").exists()
    client.close()


def test_acquire_source_does_not_overwrite_without_permission(tmp_path: Path) -> None:
    source = source_for(b"expected")
    destination = tmp_path / "source.csv"
    destination.write_bytes(b"wrong")

    with pytest.raises(FileExistsError):
        acquire_source(source, destination)
