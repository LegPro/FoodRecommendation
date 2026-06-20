# Phase 4 Evaluation: API and Catalog Service

## Objective

Prove that the deterministic core is exposed through stable, versioned, bounded, and sanitized HTTP contracts.

## Scope

Evaluate application startup, dependency injection, health/readiness, catalog endpoints, recommendation endpoint, request limits, error contracts, logging, CORS, and OpenAPI compatibility.

## Required Inputs

- API service configured with fixture artifact;
- valid and invalid artifact fixtures;
- API contract tests;
- log capture/redaction harness;
- generated OpenAPI schema.

## Evaluation Criteria

| ID | Criterion | Method | Pass threshold |
|---|---|---|---|
| P4-E01 | Valid startup | Start with supported artifact | Readiness succeeds |
| P4-E02 | Invalid startup | Start with missing/corrupt/incompatible artifact | Readiness fails; no recommendations served |
| P4-E03 | Health separation | Exercise liveness and readiness states | States are accurate and distinct |
| P4-E04 | Catalog endpoints | Query locations, cuisines, and types | Stable, valid, artifact-consistent responses |
| P4-E05 | Recommendation contract | Submit representative valid requests | Schema-valid deterministic responses |
| P4-E06 | Constraint compliance over HTTP | Recheck returned records | 100% exact compliance |
| P4-E07 | Input bounds | Submit invalid ranges, lists, text, and body size | 100% rejected before expensive work |
| P4-E08 | Stable errors | Trigger documented failures | Correct code, status, request ID, and sanitized detail |
| P4-E09 | Unknown vocabulary | Submit unknown location/cuisine | Suggestions returned without substitution |
| P4-E10 | Log privacy | Inspect captured logs | 0 raw free text, prompts, secrets, phone numbers, or reviews |
| P4-E11 | OpenAPI compatibility | Compare schema and runtime examples | Contract suite passes |
| P4-E12 | CORS and debug defaults | Exercise production configuration | Only allowed origins; no debug traces |
| P4-E13 | Concurrent safety | Run concurrent requests | No cross-request state leakage or unstable output |
| P4-E14 | Request traceability | Inspect success and error flows | Request ID present throughout |

## Mandatory Edge Cases

Evaluate all `EC-API-*` and `EC-REQ-*` cases, plus:

- `EC-ART-002` through `EC-ART-006` for startup;
- `EC-FLT-003` through `EC-FLT-006` through HTTP;
- `EC-SEC-001`, `EC-SEC-004`, `EC-SEC-006`, and `EC-SEC-012`.

## Contract Assertions

- all public routes are under `/api/v1`;
- response bodies match declared schemas;
- unsupported fields follow a consistent documented policy;
- internal score details are absent unless an authorized debug/evaluation mode is used;
- health responses expose versions but not paths, environment values, or secrets;
- LLM failure is not yet relevant and `llm_available` accurately reports disabled.

## Zero-Tolerance Metrics

- hard-constraint violations through API: 0;
- unsanitized stack traces or secrets in responses: 0;
- raw free-text occurrences in normal logs: 0;
- OpenAPI/runtime contract mismatches: 0;
- recommendations served while catalog readiness is false: 0.

## Promotion Gate

`PASS` requires P4-E01 through P4-E14 and all zero-tolerance metrics. A public-service promotion also requires request/rate limits appropriate to its exposure.

## Recorded Result

The June 20, 2026 evaluation passed. See [result.md](./result.md) and the [sanitized API evidence](../../reports/phase-4/api-evidence.json).
