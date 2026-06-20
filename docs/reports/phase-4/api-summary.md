# Phase 4 API Summary

On June 20, 2026, the deterministic core was exposed through a FastAPI app factory with versioned routes under `/api/v1`.

Implemented endpoints:

- `GET /api/v1/health`
- `GET /api/v1/ready`
- `GET /api/v1/catalog/metadata`
- `GET /api/v1/catalog/locations`
- `GET /api/v1/catalog/cuisines`
- `GET /api/v1/catalog/restaurant-types`
- `POST /api/v1/recommendations`

The API starts from the active validated artifact, reports readiness separately from liveness, and refuses recommendations when the catalog is unavailable. Recommendation responses include request IDs, artifact/scoring versions, normalized hard constraints, filter-stage counts, reason codes, deterministic explanations, and the static historical dataset warning. Internal score breakdowns are intentionally omitted from the public response.

The active-artifact smoke test returned three Indiranagar Italian recommendations in 19.877 ms and returned `UNKNOWN_LOCATION` for an unknown location. Contract tests cover invalid startup, unknown vocabulary, no exact matches, request bounds, CORS, log redaction, OpenAPI generation, and concurrent request stability.

Public Groq/LLM availability is reported as disabled in this phase. Groq integration remains Phase 6 work.
