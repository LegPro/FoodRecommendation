# Phase 0 Evaluation: Project Foundation

## Objective

Determine whether the repository is reproducibly installable and ready for implementation without requiring the production dataset, network access during tests, or LLM credentials.

## Scope

Evaluate Phase 0 deliverables from [implementation-plan.md](../../implementation-plan.md): package layout, dependency management, settings, repository hygiene, quality commands, CI, and foundational ADRs.

## Required Inputs

- clean repository checkout;
- declared supported Python version;
- dependency manifest and lock file;
- `.env.example`;
- CI configuration;
- documented developer commands.

## Evaluation Criteria

| ID | Criterion | Method | Pass threshold |
|---|---|---|---|
| P0-E01 | Clean installation | Install from documented command in a clean environment | Succeeds without undocumented steps |
| P0-E02 | Package import | Import top-level package and settings | 100% success |
| P0-E03 | Reproducible dependencies | Install twice from lock file | Resolved direct dependency versions are identical |
| P0-E04 | Formatting and linting | Run configured checks | No errors |
| P0-E05 | Static typing | Run configured type checker | No errors in project code |
| P0-E06 | Test baseline | Run test suite | 100% pass |
| P0-E07 | Offline CI behavior | Run normal tests without dataset/provider access | No external dependency required |
| P0-E08 | Safe default configuration | Load settings with no secrets | Application configuration loads with LLM disabled |
| P0-E09 | Invalid configuration | Enable LLM without required settings | Clear validation failure or declared unavailable state |
| P0-E10 | Repository hygiene | Inspect tracked/staged files | No raw data, generated artifacts, secrets, caches, or local environments |
| P0-E11 | Cross-platform paths | Run path-focused tests | No hard-coded platform separator failures |
| P0-E12 | ADR coverage | Review foundational ADRs | All Phase 0 architecture decisions recorded |

## Mandatory Edge Cases

Evaluate `EC-FND-001` through `EC-FND-010` from [edgecase.md](../../edgecase.md), with special attention to:

- missing LLM credentials in disabled mode;
- secret redaction;
- offline test execution;
- raw-data and `.env` exclusion;
- path handling.

## Evidence to Capture

- runtime and package-manager versions;
- install output summary;
- lint, type-check, and test summaries;
- CI run URL or exported result;
- tracked-file hygiene check;
- settings test output;
- ADR list.

## Promotion Gate

`PASS` requires:

- P0-E01 through P0-E12 pass;
- no P0 edge-case failure;
- no secret or raw dataset is tracked;
- CI succeeds from a clean environment.

`CONDITIONAL PASS` may be used only for a documented non-security documentation gap that does not affect reproducibility. Otherwise the result is `FAIL`.

## Latest Evaluation

See [result.md](./result.md) for the local Phase 0 implementation evaluation performed on June 13, 2026.

