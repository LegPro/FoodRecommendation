"""Pinned source metadata and local file verification."""

import hashlib
import json
import os
from pathlib import Path

import httpx
from pydantic import BaseModel, ConfigDict, Field


class DatasetSource(BaseModel):
    """Immutable metadata needed to reproduce the source download."""

    model_config = ConfigDict(frozen=True)

    dataset_id: str
    revision: str = Field(min_length=40, max_length=40)
    filename: str
    download_url: str
    size_bytes: int = Field(gt=0)
    sha256: str = Field(min_length=64, max_length=64)
    upstream_dataset: str
    upstream_version: str
    data_as_of: str
    expected_columns: tuple[str, ...]


class SourceVerification(BaseModel):
    """Result of verifying a local source file."""

    path: str
    exists: bool
    expected_size_bytes: int
    actual_size_bytes: int | None
    expected_sha256: str
    actual_sha256: str | None
    valid: bool


def load_source(path: Path) -> DatasetSource:
    """Load and validate pinned source metadata."""
    return DatasetSource.model_validate_json(path.read_text(encoding="utf-8"))


def sha256_file(path: Path, chunk_size: int = 1024 * 1024) -> str:
    """Calculate a file checksum without loading it into memory."""
    digest = hashlib.sha256()
    with path.open("rb") as source:
        for chunk in iter(lambda: source.read(chunk_size), b""):
            digest.update(chunk)
    return digest.hexdigest()


def verify_source(source: DatasetSource, path: Path) -> SourceVerification:
    """Verify local size and checksum against the pinned source specification."""
    if not path.exists():
        return SourceVerification(
            path=str(path),
            exists=False,
            expected_size_bytes=source.size_bytes,
            actual_size_bytes=None,
            expected_sha256=source.sha256,
            actual_sha256=None,
            valid=False,
        )
    actual_size = path.stat().st_size
    actual_sha256 = sha256_file(path)
    return SourceVerification(
        path=str(path),
        exists=True,
        expected_size_bytes=source.size_bytes,
        actual_size_bytes=actual_size,
        expected_sha256=source.sha256,
        actual_sha256=actual_sha256,
        valid=actual_size == source.size_bytes and actual_sha256 == source.sha256,
    )


def acquire_source(
    source: DatasetSource,
    path: Path,
    *,
    overwrite: bool = False,
    client: httpx.Client | None = None,
) -> SourceVerification:
    """Download, verify, and atomically publish the pinned source file."""
    if path.exists():
        existing = verify_source(source, path)
        if existing.valid:
            return existing
        if not overwrite:
            raise FileExistsError("destination exists but does not match the pinned source")

    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(f"{path.suffix}.part")
    temporary.unlink(missing_ok=True)
    owns_client = client is None
    active_client = client or httpx.Client(follow_redirects=True, timeout=300)
    try:
        with active_client.stream("GET", source.download_url) as response:
            response.raise_for_status()
            with temporary.open("wb") as output:
                for chunk in response.iter_bytes(1024 * 1024):
                    output.write(chunk)
        downloaded = verify_source(source, temporary)
        if not downloaded.valid:
            raise ValueError("downloaded file does not match the pinned size and checksum")
        os.replace(temporary, path)
        return verify_source(source, path)
    finally:
        temporary.unlink(missing_ok=True)
        if owns_client:
            active_client.close()


def write_json(model: BaseModel, path: Path) -> None:
    """Write a Pydantic model as stable, readable JSON."""
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = model.model_dump(mode="json")
    path.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")
