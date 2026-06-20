"""Grounded restaurant recommendation package."""

from importlib.metadata import PackageNotFoundError, version

try:
    __version__ = version("restaurant-recommender")
except PackageNotFoundError:  # pragma: no cover - package metadata is absent in source-only use.
    __version__ = "0.0.0"

__all__ = ["__version__"]
