# Phase 8 Evaluation: Hardening and Deployment

## Objective

Decide whether a specific application and artifact pair is safe, measurable, reproducible, and ready for release with a tested rollback path.

## Scope

Evaluate the complete system: curated evaluation suite, quality gates, performance, security, privacy, observability, packaging, staging, smoke testing, release, rollback, and documentation.

## Required Inputs

- immutable application revision/image;
- immutable catalog artifact and manifest;
- versioned scoring and fallback configuration;
- prompt/provider/model versions if LLM mode is included;
- complete automated test results;
- versioned evaluation JSONL suite;
- deployment and rollback procedures;
- staging environment and production-like configuration.

## Evaluation Criteria

| ID | Criterion | Method | Pass threshold |
|---|---|---|---|
| P8-E01 | Full automated suite | Run unit, property, integration, contract, UI, and evaluation suites | 100% required tests pass |
| P8-E02 | Exact constraint compliance | Evaluate all exact recommendations | 100% |
| P8-E03 | Candidate grounding | Validate every assisted recommendation ID | 100%; 0 violations |
| P8-E04 | Factual grounding | Validate explanations and displayed facts | 100%; 0 unsupported claims |
| P8-E05 | Relaxation disclosure | Compare original/effective requests and response | 100% complete and correct |
| P8-E06 | Deterministic repeatability | Replay identical versioned requests | 100% identical deterministic behavior |
| P8-E07 | No-match correctness | Run all curated no-match cases | 100% expected mode and policy behavior |
| P8-E08 | Performance | Run declared load profile | Meets accepted p50/p95/p99, memory, and startup budgets |
| P8-E09 | Provider reliability | Run failure and latency scenarios | Deterministic fallback meets service objective |
| P8-E10 | Security review | Run threat checklist and vulnerability scans | No unresolved critical/high release blocker |
| P8-E11 | Privacy review | Inspect logs, traces, analytics, and provider payloads | No prohibited data exposure |
| P8-E12 | Observability | Verify metrics, logs, probes, and alerts | All critical signals present and actionable |
| P8-E13 | Reproducible packaging | Rebuild image and verify versions | Reproducible inputs and declared immutable versions |
| P8-E14 | Staging smoke tests | Run API and UI critical paths | 100% pass |
| P8-E15 | Rollback | Deploy prior image/artifact pair after controlled failure | Successful within accepted recovery objective |
| P8-E16 | Documentation | Execute setup, operations, release, and rollback docs | No undocumented critical step |

## Release Quality Gates

These thresholds are mandatory:

| Metric | Threshold |
|---|---|
| Exact hard-constraint compliance | 100% |
| Candidate-set violation rate | 0% |
| Unsupported factual claim rate | 0% |
| Relaxation disclosure accuracy | 100% |
| Deterministic repeatability | 100% |
| No-match policy accuracy | 100% on curated cases |
| Critical automated test pass rate | 100% |
| Raw free text/secrets in normal logs | 0 occurrences |
| Critical unresolved security vulnerabilities | 0 |
| Successful rollback exercise | Required |

Ranking relevance, availability, latency, memory, and cost thresholds must be declared before the release candidate is evaluated. They may vary by hosting tier, but cannot be changed after results are seen without documenting a new evaluation run.

## Required Evaluation Coverage

The release suite must include:

- every P0 case in [edgecase.md](../../edgecase.md) relevant to shipped capabilities;
- the cross-phase regression set from `edgecase.md`;
- normal, boundary, missing-data, malformed, duplicate, no-match, relaxed, adversarial, and concurrent cases;
- deterministic and LLM-disabled operation;
- LLM success and failure modes if LLM is shipped;
- supported browser and viewport journeys;
- deployment compatibility and rollback cases.

## Performance Record

Capture:

- declared test hardware/environment and load profile;
- startup and readiness duration;
- memory and CPU utilization;
- metadata endpoint p50/p95/p99;
- deterministic recommendation p50/p95/p99;
- assisted recommendation p50/p95/p99;
- timeout and fallback rate;
- concurrent request throughput and error rate;
- prompt token distribution and provider cost.

## Security and Privacy Record

Capture:

- dependency and container scan results;
- prompt-injection evaluation result;
- secret and log-redaction checks;
- CORS, trusted-host, request-limit, and rate-limit verification;
- container user and filesystem permissions;
- provider payload inspection;
- data retention and deletion policy review;
- approved exceptions with expiry dates.

## Deployment and Rollback Exercise

1. Deploy the release candidate and its exact artifact to staging.
2. Verify liveness, readiness, version metadata, and catalog checksum.
3. Run API and UI smoke tests.
4. Introduce or simulate a release-blocking failure.
5. Roll back both application and artifact to the prior compatible pair.
6. Re-run readiness and smoke tests.
7. Record recovery duration and any manual intervention.

Application rollback without artifact rollback is insufficient unless compatibility has been explicitly tested.

## Evidence Package

The release evaluation package must contain:

- standard evaluation record;
- test and coverage reports;
- machine-readable and human-readable evaluation results;
- application image digest;
- artifact checksum and manifest;
- all relevant configuration versions;
- performance report;
- security/privacy review;
- staging smoke-test report;
- rollback report;
- accepted-risk register;
- final release decision and approver.

## Promotion Gate

`PASS` requires P8-E01 through P8-E16 and every mandatory release quality gate.

`CONDITIONAL PASS` is not allowed for groundedness, constraint compliance, privacy leakage, critical security, artifact integrity, or rollback failures. A release failing any of those criteria is `FAIL`.

