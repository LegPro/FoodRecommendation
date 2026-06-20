# Phase 2 Evaluation: Ingestion and Artifact Pipeline

## Objective

Prove that the offline pipeline produces a valid, deterministic, versioned, and safely published serving artifact from the pinned source.

## Scope

Evaluate loading, normalization, stable IDs, deduplication, validation, Parquet and manifest generation, atomic activation, CLI behavior, and compatibility checks.

## Required Inputs

- pinned raw source or synthetic equivalent;
- small committed raw fixture;
- artifact schema and quality configuration;
- ingestion CLI;
- generated Parquet, manifest, and reports;
- previous valid artifact for failure/rollback tests.

## Evaluation Criteria

| ID | Criterion | Method | Pass threshold |
|---|---|---|---|
| P2-E01 | End-to-end build | Build fixture and full artifact | Completes successfully for accepted input |
| P2-E02 | Schema validity | Validate produced Parquet and manifest | 100% required columns/types valid |
| P2-E03 | Range validity | Scan normalized records | 0 served invalid ratings, negative votes, or negative costs |
| P2-E04 | Required identity | Scan served records | 100% have non-empty name, location, and unique ID |
| P2-E05 | Stable IDs | Rebuild with reordered input | 100% unchanged IDs for unchanged identities |
| P2-E06 | Deterministic artifact | Repeat identical versioned build | Logical artifact content and reported metrics are identical |
| P2-E07 | Deduplication safety | Run duplicate fixture suite | All expected merges and non-merges pass |
| P2-E08 | Provenance | Inspect manifest | Source, checksum, versions, counts, and timestamp present |
| P2-E09 | Checksum enforcement | Corrupt artifact | Validation/load rejects it |
| P2-E10 | Schema compatibility | Supply unsupported schema | Validation/load rejects it |
| P2-E11 | Atomic publication | Inject failures at write/manifest/activation stages | Previous artifact remains active in all cases |
| P2-E12 | CLI operation | Run profile/build/validate/inspect commands | Stable exit codes and actionable output |
| P2-E13 | Sensitive-data exclusion | Inspect online artifact | Excluded raw reviews, phone numbers, and unnecessary fields absent |
| P2-E14 | Quality threshold enforcement | Inject threshold breach | Build warns or fails exactly as configured |

## Mandatory Edge Cases

Evaluate:

- all `EC-NRM-*` cases;
- all `EC-DED-*` cases;
- all `EC-ART-*` cases;
- `EC-DAT-002`, `EC-DAT-004`, `EC-DAT-007`, and `EC-DAT-012`.

P0 cases require automated tests, including false branch merging, hash collision detection, checksum mismatch, unsupported schema, duplicate IDs, and failed activation.

## Metrics

Record:

- raw, rejected, duplicate-group, and served counts;
- parse failures by field;
- missing ratios after normalization;
- conflicts resolved by field;
- artifact size and build duration;
- ID stability rate;
- logical content diff between repeated builds.

Required thresholds:

- unique served IDs: 100%;
- valid required fields: 100%;
- invalid numeric ranges in served artifact: 0;
- partial artifact activation: 0;
- stable IDs for unchanged identities: 100%.

## Evidence to Capture

- build and validation command outputs;
- manifests for two repeated builds;
- logical artifact comparison;
- duplicate decision report;
- fault-injection results;
- quality report and threshold outcome.

## Promotion Gate

`PASS` requires P2-E01 through P2-E14, all required thresholds, and no P0 artifact-integrity or identity failure. The full artifact must be reproducible from one documented command.

## Recorded Result

The June 13, 2026 evaluation passed. See [result.md](./result.md) and the [sanitized build evidence](../../reports/phase-2/build-evidence.json).
