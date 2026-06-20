# Phase 1 Evaluation: Dataset Discovery and Decisions

## Objective

Determine whether the selected dataset is legally and technically suitable and whether schema, parsing, deduplication, and quality decisions are supported by real evidence.

## Scope

Evaluate source acquisition, profiling, field mapping, malformed values, duplicate analysis, processing-library selection, artifact schema version 1, and quality thresholds.

## Required Inputs

- pinned dataset identifier and immutable revision;
- source checksum and acquisition metadata;
- generated profile report;
- field mapping and schema proposal;
- parsing examples and fixtures;
- duplicate analysis;
- license and attribution assessment;
- data-processing ADR;
- proposed quality thresholds.

## Evaluation Criteria

| ID | Criterion | Method | Pass threshold |
|---|---|---|---|
| P1-E01 | Source identity | Verify dataset ID, revision, and checksum | All present and reproducible |
| P1-E02 | License suitability | Review source and upstream terms | Usage and distribution are permitted or clearly constrained |
| P1-E03 | Schema completeness | Compare actual fields to required domain fields | Every required field mapped or an approved alternative exists |
| P1-E04 | Type profiling | Inspect observed types and malformed samples | All key fields characterized |
| P1-E05 | Missing-data profile | Verify null and empty-value metrics | Metrics exist for every serving field |
| P1-E06 | Sensitive-field handling | Inspect profiler output | No raw reviews, phone numbers, or unnecessary personal data exposed |
| P1-E07 | Parsing coverage | Run parser fixtures against observed formats | Every accepted format has a test; unsupported formats are reported |
| P1-E08 | Duplicate analysis | Review representative duplicate groups and branches | False-merge risks documented and policy proposed |
| P1-E09 | Processing-library decision | Reproduce representative prototype | ADR includes evidence and trade-offs |
| P1-E10 | Artifact schema | Review types, nullability, ranges, and exclusions | Version 1 schema is internally consistent and accepted |
| P1-E11 | Quality thresholds | Replay profile against proposed thresholds | Thresholds classify current data intentionally |
| P1-E12 | Dataset limitations | Review documentation | Historical-data, geography, quality, and attribution limits are explicit |

## Mandatory Edge Cases

Run or review fixtures for:

- `EC-DAT-001` through `EC-DAT-012`;
- `EC-NRM-001` through `EC-NRM-028`;
- `EC-DED-003`, `EC-DED-004`, `EC-DED-006`, and `EC-DED-007`.

The phase must explicitly decide ambiguous cost ranges, zero costs, unknown booleans, location/listing-area semantics, and branch deduplication.

## Quantitative Report

Record at minimum:

- source rows and columns;
- missing ratio per serving field;
- malformed ratio for ratings, votes, costs, and booleans;
- unique locations, cuisines, and restaurant types;
- exact and probable duplicate counts;
- distribution summaries for rating, votes, and cost;
- rejected-field and excluded-text sizes.

These are baselines, not universal pass thresholds. Unexpected omissions or unexplained anomalies fail the phase.

## Evidence to Capture

- profile command and machine-readable report;
- sampled malformed-value report with sensitive data removed;
- source and license references;
- schema and parsing decision review notes;
- duplicate-review sample and conclusions;
- ADR and threshold configuration.

## Promotion Gate

`PASS` requires:

- P1-E01 through P1-E12 pass;
- no unresolved licensing or provenance issue;
- artifact schema version 1 is approved;
- parsing and deduplication policies are implementable;
- no P0 dataset or privacy edge case remains unresolved.

If the dataset is unsuitable, the correct decision is `FAIL` with a replacement-dataset action, not a conditional promotion.

## Latest Evaluation

See [result.md](./result.md) for the Phase 1 implementation evaluation performed on June 13, 2026.

