# Phase 7 Manual Frontend Summary

Evaluation date: 2026-06-20

Phase 7 now has a basic static frontend for manual testing under `frontend/`. It is intentionally no-build and uses the existing FastAPI API directly.

## Run

Start the API:

```powershell
.\.venv\Scripts\python.exe -m uvicorn "restaurant_recommender.api:create_app" --factory --reload --port 8000
```

Serve the frontend:

```powershell
.\.venv\Scripts\python.exe -m http.server 3000 -d frontend
```

Open `http://127.0.0.1:3000` or `http://localhost:3000`.

## Covered Manual Journeys

- exact search with structured catalog controls;
- no-match suggestions when relaxation is not authorized;
- authorized relaxation with visible applied changes;
- applying a proposed relaxation back into the form;
- unknown location or cuisine suggestions from API errors;
- loading, validation-error, and unavailable-service states;
- LLM metadata and deterministic fallback display;
- stale request cancellation for rapid submissions.

## Current Gate Status

Automated repository checks pass, including static frontend safety checks. Full Phase 7 promotion still needs browser-based accessibility, responsive, stale-response, and usability review.
