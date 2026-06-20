# ADR-005: Use Polars for Data Processing

- **Status:** Accepted
- **Date:** 2026-06-13

## Context

The pinned source is a 574,072,999-byte CSV containing 51,717 rows, 17 columns, and very large quoted review fields. Phase 1 required a processing-library decision based on actual compatibility, clarity, memory use, and Parquet support.

## Decision

Use Polars for dataset profiling and the Phase 2 ingestion dataframe pipeline. Keep parsing and normalization rules as pure Python functions so domain behavior remains independently testable.

## Evidence

On CPython 3.12.6 and Polars 1.41.2, the complete pinned CSV:

- parsed correctly as 51,717 rows and 17 string columns;
- loaded in approximately 0.83 seconds during the recorded profile run;
- used an estimated 545.46 MiB as an eager dataframe;
- completed the full sanitized profile in approximately 7.71 seconds;
- supports the planned Parquet artifact directly.

The source size is manageable for offline eager processing on the development machine. Online serving remains independent of Polars through the planned catalog interface.

## Consequences

- Polars becomes a runtime dependency for ingestion and profiling.
- Phase 2 should use lazy operations where they improve peak memory without obscuring validation logic.
- Parser tests remain library-independent.
- If deployment constraints make Polars unsuitable, replacement requires an ADR and unchanged artifact/domain contracts.
