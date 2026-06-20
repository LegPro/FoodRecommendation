# Phase 3 Evaluation Result

## Evaluation Record

| Field | Value |
|---|---|
| Phase | 3 - Deterministic Recommendation Core |
| Evaluation date | 2026-06-20 |
| Runtime | CPython 3.12.6 |
| Artifact version | `341f95c24fd4af22` |
| Scoring version | `1.0` |
| Alias version | `1.0` |
| Decision | PASS |

## Criteria Results

| ID | Result | Evidence |
|---|---|---|
| P3-E01 | Pass | Parquet catalog implementation passes contract-style metadata, lookup, resolution, and query tests |
| P3-E02 | Pass | Exact, alias, unknown, and suggestion behavior is tested; no silent substitution |
| P3-E03 | Pass | Every returned candidate is filtered through AND hard constraints before scoring |
| P3-E04 | Pass | Unknown cost, rating, and amenities never satisfy positive hard constraints |
| P3-E05 | Pass | Budget tightening and rating tightening cannot add candidates |
| P3-E06 | Pass | Bayesian rating, vote confidence, budget fit, cuisine coverage, and soft-match terms are tested |
| P3-E07 | Pass | Repeated requests and tied-score cases produce stable ID ordering |
| P3-E08 | Pass | Large eligible sets are capped at the configured candidate bound |
| P3-E09 | Pass | Reason codes are generated from filter and record evidence only |
| P3-E10 | Pass | Explanations use restaurant fields and known unknown disclosures only |
| P3-E11 | Pass | Empty intersections return `NO_EXACT_MATCHES`; unknown vocabulary returns stable invalid-request codes |
| P3-E12 | Pass | `catalog` and `recommend` CLI workflows pass fixture tests and full-artifact smoke runs |
| P3-E13 | Pass | Outputs include artifact, alias, and scoring versions |
| P3-E14 | Pass | Full-artifact metadata p95 is 0.103 ms and recommendation p95 is 11.812 ms |

## Quantitative Results

| Metric | Result |
|---|---:|
| Served restaurants | 12,460 |
| Artifact size | 931,267 bytes |
| Process working set after load | 155,181,056 bytes |
| Catalog load duration | 1,072 ms |
| Metadata query p50 / p95 | 0.042 ms / 0.103 ms |
| Recommendation p50 / p95 | 4.431 ms / 11.812 ms |
| Candidate bound | 20 |
| Hard-constraint violations | 0 |
| Returned IDs absent from artifact | 0 |
| Unsupported explanation facts | 0 |
| Nondeterministic repeated-request order | 0 |

## Test Evidence

```text
ruff check: all checks passed
ruff format --check: 38 files already formatted
mypy: no issues in 38 source files
pytest: 75 tests passed
coverage: 90.35%
```

## Serving-Store Decision

Gate B is resolved: keep the in-memory Parquet-backed catalog for Phase 4. The active artifact has 12,460 served restaurants, low memory requirements for a local/small hosted process, and recommendation p95 latency far below the 300 ms target. DuckDB or lazy Parquet scans are not justified yet.

## Evidence Package

- [Performance evidence](../../reports/phase-3/performance-evidence.json)
- [Recommendation summary](../../reports/phase-3/recommendation-summary.md)
- [Scoring config](../../../config/scoring.v1.json)
- [Vocabulary aliases](../../../config/vocabulary-aliases.v1.json)
- [Phase 3 evaluation criteria](./eval.md)

Phase 3 passes its promotion gate. Phase 4 may expose this deterministic core through API and readiness contracts.
