# Phase 3 Evaluation: Deterministic Recommendation Core

## Objective

Prove that the system can return useful, stable, constraint-compliant recommendations without an API or LLM.

## Scope

Evaluate domain models, catalog repository, vocabulary resolution, hard filtering, ranking, score breakdowns, deterministic explanations, orchestration, CLI behavior, and full-artifact performance.

## Required Inputs

- validated fixture and full artifacts;
- scoring configuration and version;
- domain and catalog implementations;
- deterministic recommendation CLI;
- curated exact, unknown-data, tie, and no-match cases.

## Evaluation Criteria

| ID | Criterion | Method | Pass threshold |
|---|---|---|---|
| P3-E01 | Repository contract | Run implementation against contract suite | 100% pass |
| P3-E02 | Vocabulary resolution | Test exact, alias, unknown, and ambiguous inputs | No silent substitution |
| P3-E03 | Hard-constraint compliance | Evaluate every returned exact candidate | 100% compliance |
| P3-E04 | Unknown-value semantics | Test missing cost/rating/amenities | 0 unknown values satisfy positive hard constraints |
| P3-E05 | Filter monotonicity | Property-test budget and rating changes | 100% invariant pass |
| P3-E06 | Scoring correctness | Compare terms to reference calculations | Exact or declared numeric tolerance |
| P3-E07 | Stable ordering | Repeat and reorder artifact input | 100% identical deterministic order |
| P3-E08 | Candidate bounding | Generate large eligible set | Configured bound always respected |
| P3-E09 | Reason grounding | Compare reason codes to record evidence | 100% supported |
| P3-E10 | Explanation grounding | Inspect generated numeric and amenity claims | 0 unsupported claims |
| P3-E11 | No-match behavior | Run empty intersections | Explicit no-match; no partial candidate leakage |
| P3-E12 | CLI workflow | Run representative commands | Correct results, metadata, and exit behavior |
| P3-E13 | Version traceability | Inspect output | Artifact and scoring versions always present |
| P3-E14 | Full-artifact performance | Benchmark startup and recommendation | Meets accepted Phase 3 targets or triggers Gate B decision |

## Mandatory Scenario Set

Include:

- exact budget and rating boundaries;
- missing cost, rating, booking, and ordering values;
- one-of-many cuisine matching;
- eligible and ineligible branches of the same chain;
- empty filter intersection;
- high rating with low votes;
- zero votes;
- all scores tied;
- more candidates than the configured bound;
- fewer candidates than requested;
- identical requests repeated and input row order changed.

Reference `EC-REQ-*`, `EC-FLT-*`, `EC-RNK-*`, and `EC-EXP-*` from [edgecase.md](../../edgecase.md).

## Zero-Tolerance Metrics

- hard-constraint violations: 0;
- unknown values incorrectly satisfying positive constraints: 0;
- unsupported explanation facts: 0;
- nondeterministic order for identical versioned input: 0;
- returned IDs absent from the active artifact: 0.

## Performance Evidence

Record on declared hardware:

- artifact size and served restaurant count;
- startup and index-build duration;
- process memory after load;
- metadata query p50/p95;
- recommendation p50/p95;
- candidate counts after each filter.

If initial targets are missed, document Gate B's in-memory versus DuckDB/lazy-Parquet decision before promotion.

## Promotion Gate

`PASS` requires P3-E01 through P3-E14, all zero-tolerance metrics, and a resolved serving-store decision. Ranking relevance can continue to improve, but eligibility and determinism cannot be waived.

## Recorded Result

The June 20, 2026 evaluation passed. See [result.md](./result.md) and the [sanitized performance evidence](../../reports/phase-3/performance-evidence.json).
