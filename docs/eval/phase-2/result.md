# Phase 2 Evaluation Result

## Evaluation Record

| Field | Value |
|---|---|
| Phase | 2 - Ingestion and Artifact Pipeline |
| Evaluation date | 2026-06-13 |
| Runtime | CPython 3.12.6 |
| Artifact version | `341f95c24fd4af22` |
| Artifact SHA-256 | `341f95c24fd4af224e193983024234ae077588bc5539eb488532a46a7c5166a3` |
| Artifact schema | 1.0 |
| Decision | PASS |

## Criteria Results

| ID | Result | Evidence |
|---|---|---|
| P2-E01 | Pass | Full pinned source and committed fixture build successfully through one CLI command |
| P2-E02 | Pass | Active Parquet validates all 19 required columns and types |
| P2-E03 | Pass | Artifact quality scan reports zero invalid ratings, votes, or costs |
| P2-E04 | Pass | All 12,460 records have required identity fields and 12,460 unique IDs |
| P2-E05 | Pass | Reordered fixture test preserves 100% of IDs and record content |
| P2-E06 | Pass | Two full builds produced the same SHA-256, version, counts, and zero logical differences |
| P2-E07 | Pass | Merge, non-merge, branch, conflict, union, order, and collision tests pass |
| P2-E08 | Pass | Manifest records source identity/checksum, algorithm versions, counts, timestamp, duration, and report paths |
| P2-E09 | Pass | Corrupted artifact checksum is rejected by validation |
| P2-E10 | Pass | Unsupported artifact schema version is rejected |
| P2-E11 | Pass | Fault injection at artifact, reports, manifest, and activation stages preserves the prior pointer |
| P2-E12 | Pass | `profile`, `build`, `validate`, and `inspect` CLI behavior is tested; full commands succeeded |
| P2-E13 | Pass | Serving schema excludes phone, raw reviews, menu items, and other unnecessary sensitive text |
| P2-E14 | Pass | Source and artifact quality gates pass; injected row-threshold failure publishes nothing |

## Quantitative Results

| Metric | Result |
|---|---:|
| Raw rows | 51,717 |
| Rejected rows | 45 |
| Duplicate groups | 10,282 |
| Served restaurants | 12,460 |
| Unique ID rate | 100% |
| Stable ID rate | 100% |
| Invalid served numeric values | 0 |
| Partial activations in fault tests | 0 |
| Artifact size | 931,267 bytes |
| First build duration | 18.23 seconds |
| Repeated-build logical differences | 0 rows |

The artifact quality report passed with two expected warnings: rating is unknown for 2,989 restaurants and cost for two is unknown for 46. Unknown values are retained as null and cannot silently satisfy later numeric constraints.

## Test Evidence

```text
ruff check: all checks passed
mypy: no issues in 32 source files
pytest: 68 tests passed
coverage: 91.41%
full artifact validation: valid, 12,460 rows
repeated full build: identical artifact SHA-256 and version
```

## Evidence Package

- [Build evidence](../../reports/phase-2/build-evidence.json)
- [Build summary](../../reports/phase-2/build-summary.md)
- [Artifact schema](../../../config/artifact-schema.v1.json)
- [Quality thresholds](../../../config/quality-thresholds.v1.json)
- [Phase 2 evaluation criteria](./eval.md)

Generated artifacts and detailed operational reports are intentionally ignored under `data/processed/`; they can be reproduced locally with `restaurant-recommender data build`.

## Promotion Decision

Phase 2 passes its promotion gate. Phase 3 may consume the active manifest and Parquet catalog through a compatibility-checking repository implementation. Dataset licensing restrictions remain unchanged and continue to block public or commercial redistribution.
