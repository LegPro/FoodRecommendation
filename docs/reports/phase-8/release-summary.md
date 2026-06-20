# Phase 8 Release Hardening Summary

Evaluation date: 2026-06-20

Phase 8 adds the local release-readiness layer for the restaurant recommender:

- versioned release evaluation suite: `eval/cases.phase8.v1.jsonl`;
- release evaluation runner: `eval/run_eval.py`;
- machine-readable and human-readable release reports;
- coarse operational metrics endpoint: `/api/v1/metrics`;
- Docker packaging scaffold with non-root runtime user and health check;
- operations, smoke-test, release, rollback, security, and privacy documentation.

## Automated Results

| Gate | Result |
|---|---|
| `.\.venv\Scripts\ruff.exe check .` | PASS |
| `.\.venv\Scripts\ruff.exe format --check .` | PASS |
| `.\.venv\Scripts\mypy.exe src tests` | PASS |
| `.\.venv\Scripts\pytest.exe` | PASS, 107 tests, 90.85% coverage |
| `.\.venv\Scripts\python.exe eval\run_eval.py` | PASS, 8/8 evaluation cases |

## Release Evaluation Metrics

- Exact constraint compliance: 100.0%
- Candidate-set violation rate: 0.0
- Unsupported factual claim rate: 0.0
- Relaxation disclosure accuracy: 100.0%
- Deterministic repeatability: 100.0%
- No-match policy accuracy: 100.0%
- Latency p50/p95/p99: 11.991/148.124/148.124 ms

## Decision

`LOCAL_RELEASE_CANDIDATE`. The local zero-tolerance recommendation, grounding, fallback, and repeatability gates pass.

Full Phase 8 production `PASS` still requires an actual staging environment, dependency/container vulnerability scan, browser accessibility run, container build verification, and rollback drill against a previous image/artifact pair.
