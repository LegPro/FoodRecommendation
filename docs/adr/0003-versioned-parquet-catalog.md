# ADR-003: Use a Versioned Parquet Catalog

- **Status:** Accepted
- **Date:** 2026-06-13

## Context

The source dataset requires normalization and deduplication but is static during online recommendation requests. Repeating this work at application startup would be slow and difficult to reproduce.

## Decision

Transform pinned source data offline into an immutable Parquet artifact with a JSON manifest. Online code accesses it through a `RestaurantCatalog` repository interface. The initial implementation may use in-memory indexes and later adopt DuckDB or lazy Parquet scans without changing domain policies.

## Consequences

- Dataset provenance and serving behavior can be versioned and reproduced.
- Artifact schema compatibility and checksum validation become startup requirements.
- Generated and raw data remain outside version control except for synthetic fixtures.

