# Security And Privacy Review

Phase 8 baseline review for the local/static deployment target.

## Controls Present

- Request body limit enforced by API middleware.
- Pydantic request validation forbids unexpected recommendation fields.
- CORS origins are explicitly configured.
- Health, readiness, metadata, and metrics responses avoid secrets and local filesystem paths.
- `.env` and generated data are ignored by version control.
- LLM mode is disabled by default.
- Groq credentials are read from runtime environment only.
- LLM prompts exclude raw reviews, phone numbers, full addresses, source URLs, menus, score breakdowns, and raw free text.
- LLM output is schema-, candidate-ID-, reason-code-, fact-, count-, duplicate-, and claim-validated.
- Static frontend uses `textContent` instead of HTML injection and has no telemetry library.

## Release Checklist

| Area | Status | Notes |
|---|---|---|
| Request limits | Pass | Body and result limits configured |
| Secret handling | Pass | `.env` ignored; health/metrics avoid secrets |
| Log privacy | Pass | Logs include free-text length only |
| Prompt injection | Pass | User text treated as data; provider output validated |
| Candidate grounding | Pass | Unknown IDs rejected |
| Artifact integrity | Pass | Active manifest checksum validation required at startup |
| CORS | Pass | Local UI origins explicit; production origin must be configured |
| Container user | Pass | Dockerfile runs as non-root `app` user |
| Dependency scan | Not run | Requires a scanner such as `pip-audit`, `safety`, or container platform scan |
| Rate limiting | Not implemented | Add upstream gateway or middleware before internet exposure |
| Trusted host enforcement | Not implemented | Add hosting-layer enforcement for public deployment |

## Accepted Risks Before Hosted Release

- No dependency vulnerability scanner is installed in the local locked environment.
- No rate limiter is included in the application process.
- No external alerting backend is configured.
- The dataset license remains unsuitable for public/commercial redistribution without permission.
