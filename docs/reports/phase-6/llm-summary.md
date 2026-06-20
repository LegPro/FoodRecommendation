# Phase 6 LLM Evidence Summary

Evaluation date: 2026-06-20

Phase 6 adds optional LLM assistance behind a provider-neutral interface. The deterministic recommendation and fallback path still runs first and remains authoritative. The LLM may reorder and explain only the bounded deterministic candidates after schema, candidate allow-list, reason-code, factual-claim, and unsupported-claim validation.

## Evidence

- Active artifact: `341f95c24fd4af22`
- Artifact SHA-256: `341f95c24fd4af224e193983024234ae077588bc5539eb488532a46a7c5166a3`
- Prompt version: `recommendation-assist.v1`
- Selected provider adapter: Groq
- Default provider mode: disabled

## Automated Results

| Gate | Result |
|---|---|
| `.\.venv\Scripts\ruff.exe check .` | PASS |
| `.\.venv\Scripts\ruff.exe format --check .` | PASS |
| `.\.venv\Scripts\mypy.exe src tests` | PASS |
| `.\.venv\Scripts\pytest.exe` | PASS, 94 tests, 90.72% coverage |
| `.\.venv-check\Scripts\pytest.exe` | PASS, 94 tests, 90.72% coverage |

## Security And Grounding

The suite covers disabled mode, fake assisted success, malformed output repair, unknown and duplicate IDs, unsupported reason codes, wrong numeric claims, real-time claims, provider failures, prompt minimization, and soft/hard separation.

Normal tests do not call Groq or require credentials. A local Groq configuration remains opt-in through `.env`.

## Decision

`PASS` for P6-E01 through P6-E12. Groq-assisted mode remains disabled by default because P6-E13 and P6-E14 require a later value, latency, and cost evaluation before default enablement.
