# Phase 5 Fallback Evidence Summary

Evaluation date: 2026-06-20

Phase 5 adds explicit no-match and relaxation handling on top of the Phase 4 API. The deterministic core remains authoritative: fallback planning can propose or apply only policy-approved request changes, every applied change is disclosed, and location is never changed automatically.

## Evidence

- Active artifact: `341f95c24fd4af22`
- Artifact SHA-256: `341f95c24fd4af224e193983024234ae077588bc5539eb488532a46a7c5166a3`
- Artifact schema: `1.0`
- Served restaurants: `12460`
- Fallback policy: `config/fallback-policy.v1.json`
- Scoring version: `1.0`

## Automated Results

| Gate | Result |
|---|---|
| `.\.venv\Scripts\ruff.exe check .` | PASS |
| `.\.venv\Scripts\ruff.exe format --check .` | PASS |
| `.\.venv\Scripts\mypy.exe src tests` | PASS |
| `.\.venv\Scripts\pytest.exe` | PASS, 86 tests, 91.38% coverage |
| `.\.venv-check\Scripts\pytest.exe` | PASS, 86 tests, 91.38% coverage |

## Smoke Cases

| Case | Expected mode | Observed mode | Key evidence |
|---|---|---|---|
| Exact Italian in Indiranagar under INR 1200 | `exact` | `exact` | 26 exact candidates, no relaxations |
| Italian in Indiranagar under INR 10 without permission | `suggestions` | `suggestions` | no recommendations, budget suggestions only |
| Italian in Indiranagar under INR 10 with permission | `relaxed` | `relaxed` | budget increased to INR 260, one relaxed candidate |
| African in Indiranagar, request 20 results | `exact` | `exact` | one exact result returned, no fill-driven relaxation |

## Decision

`PASS`. P5-E01 through P5-E12 are covered by automated tests plus active-artifact smoke evidence. Zero-tolerance relaxation metrics are all `0`.
