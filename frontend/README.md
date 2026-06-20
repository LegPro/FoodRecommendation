# Phase 7 Manual Test Frontend

This is a small static frontend for manually testing the Phase 4-6 API contracts during Phase 7.

## Run

Start the API:

```powershell
.\.venv\Scripts\python.exe -m uvicorn "restaurant_recommender.api:create_app" --factory --reload --port 8000
```

Serve the frontend from another terminal:

```powershell
.\.venv\Scripts\python.exe -m http.server 3000 -d frontend
```

Open:

```text
http://127.0.0.1:3000
```

The UI defaults to `http://127.0.0.1:8000` as the API base URL. The default API CORS configuration already allows `http://localhost:3000`; if your browser uses `http://127.0.0.1:3000`, add that origin to `CORS_ALLOWED_ORIGINS` or open the page via `http://localhost:3000`.

## Manual Journeys

- exact search: `Indiranagar`, `Italian`, budget `1200`;
- no-match suggestions: same search with budget `10` and relaxation unchecked;
- relaxed search: same impossible budget with relaxation checked;
- unknown location/cuisine: type values directly into the fallback text fields after clearing the select;
- low-result search: choose a rare cuisine and request 20 results;
- stale response safety: submit twice quickly while changing budget or cuisine.

The frontend does not send telemetry. It avoids `innerHTML` and renders API text with text nodes.
