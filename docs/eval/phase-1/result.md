# Phase 1 Evaluation Result

## Evaluation Record

| Field | Value |
|---|---|
| Phase | 1 - Dataset Discovery and Architecture Decisions |
| Evaluation date | 2026-06-13 |
| Runtime | CPython 3.12.6 |
| Dataset | `ManikaSaini/zomato-restaurant-recommendation` |
| Pinned revision | `5738e9eda2fad49ad51c6e0ed26e761d9b947133` |
| Source SHA-256 | `4b0c91c37585310d509873dc399fdf739c7d222fcf7a693e4461b23d25a9d43d` |
| Profile version | 1.0 |
| Threshold version | 1.0 |
| Decision | PASS for local educational prototype, subject to license restrictions |

## Criteria Results

| ID | Result | Evidence |
|---|---|---|
| P1-E01 | Pass | Pinned source config, exact 574,072,999-byte size, official LFS SHA-256, and matching local checksum |
| P1-E02 | Constrained pass | Upstream license is “Data files © Original Authors”; local educational use only, no redistribution/commercial approval |
| P1-E03 | Pass | Actual 17-column schema matches the pinned expected schema; all fields classified |
| P1-E04 | Pass | Full profile records string source types and parse outcomes for every key scalar field |
| P1-E05 | Pass | Missing counts and ratios exist for all 17 columns |
| P1-E06 | Pass | Reports contain aggregates only; raw reviews, menus, and phone values are excluded |
| P1-E07 | Pass | Executable parser fixtures cover all observed formats and defined unsupported formats |
| P1-E08 | Pass | Full duplicate analysis and branch-preserving merge policy documented |
| P1-E09 | Pass | ADR-005 selects Polars using full-file compatibility, timing, memory, and Parquet evidence |
| P1-E10 | Pass | `config/artifact-schema.v1.json` defines types, nullability, ranges, identity inputs, provenance, and exclusions |
| P1-E11 | Pass | Versioned thresholds classify the current source as passing with one expected duplicate warning |
| P1-E12 | Pass | Historical age, Bangalore scope, data quality, copyright, attribution, and deployment limits documented |

## Quantitative Results

| Metric | Result |
|---|---:|
| Rows | 51,717 |
| Columns | 17 |
| Unique restaurant names | 8,792 |
| Populated primary locations | 93 |
| Listing areas | 30 |
| Cuisine tokens | 107 |
| Restaurant-type tokens | 25 |
| Valid parsed ratings | 41,665 |
| Unknown ratings | 10,052 |
| Invalid ratings | 0 |
| Missing costs | 346 |
| Invalid costs | 0 |
| Invalid votes | 0 |
| Invalid booleans | 0 |
| Canonical URL duplicate groups | 10,293 |
| Name/location duplicate groups | 10,243 |
| Names spanning multiple locations | 1,225 |

The quality evaluator passed and emitted one warning: 96.35% of rows belong to repeated name/location groups. This is expected from source listing duplication and makes Phase 2 deduplication mandatory.

## Edge-Case Disposition

- `EC-DAT-001`, `EC-DAT-002`, `EC-DAT-003`, `EC-DAT-012`: pinned acquisition, checksum verification, temporary download, and atomic publication are implemented.
- `EC-DAT-004` through `EC-DAT-008`: expected schema, empty source, mixed string staging, row-count thresholds, and malformed scalar reporting are covered by code/tests.
- `EC-DAT-009`: sensitive text content is excluded from reports and tested.
- `EC-DAT-010`: restrictive/unclear license is explicitly constrained; public or commercial use remains blocked pending permission.
- `EC-DAT-011`: measured pinned-source facts supersede third-party summary statistics.
- `EC-NRM-001` through `EC-NRM-028`: executable parser tests and written policies define accepted, missing, invalid, and ambiguous behavior.
- `EC-DED-003`, `EC-DED-004`, `EC-DED-006`, `EC-DED-007`: name-only and phone-only merging are prohibited; branch and conflict fixtures are required in Phase 2.

## Evidence Package

- [Source metadata](../../reports/phase-1/source-metadata.json)
- [Machine-readable profile](../../reports/phase-1/dataset-profile.json)
- [Profile summary](../../reports/phase-1/dataset-profile.md)
- [Data and parsing policy](../../data-policy.md)
- [Deduplication analysis](../../deduplication-analysis.md)
- [License and attribution](../../license-and-attribution.md)
- [Artifact schema version 1](../../../config/artifact-schema.v1.json)
- [Quality thresholds version 1](../../../config/quality-thresholds.v1.json)
- [ADR-005](../../adr/0005-use-polars-for-data-processing.md)

## Test Evidence

The final local gate recorded:

```text
ruff format --check: 23 files formatted
ruff check: all checks passed
mypy: no issues in 23 source files
pytest: 48 tests passed, 95.03% coverage
source checksum verification: exact match
full profile quality decision: passed with one duplicate warning
requirements.lock comparison: exact match
```

## Restrictions Carried Forward

1. Do not commit or redistribute the raw CSV.
2. Treat the source as historical through March 15, 2019.
3. Keep phone, raw reviews, and raw menu content out of the serving artifact by default.
4. Do not begin public or commercial deployment without licensing review and permission.
5. Deduplicate conservatively by branch identity; never merge on restaurant name alone.
