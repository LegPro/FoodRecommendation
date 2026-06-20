# Operations, Release, And Rollback

This guide supports Phase 8 local and container release checks.

## Runtime Modes

- Default mode: deterministic API with `LLM_MODE=disabled`.
- Assisted mode: set `LLM_MODE=groq`, `GROQ_MODEL`, and `GROQ_API_KEY` at runtime only.
- Raw `.env` files and provider credentials must not be committed or baked into images.

## Local Release Gate

```powershell
.\.venv\Scripts\ruff.exe check .
.\.venv\Scripts\ruff.exe format --check .
.\.venv\Scripts\mypy.exe src tests
.\.venv\Scripts\pytest.exe
.\.venv\Scripts\python.exe eval\run_eval.py
```

The evaluation runner writes:

- `docs/reports/phase-8/release-evaluation.json`
- `docs/reports/phase-8/release-evaluation.md`

## Container Build

The serving artifact is intentionally not copied into the image by default because generated data is ignored and may have licensing restrictions. Mount or copy a validated immutable artifact pair at release time.

```powershell
docker build -t restaurant-recommender:0.1.0 .
docker run --rm -p 8000:8000 `
  -v "${PWD}\data\processed:/app/data/processed:ro" `
  restaurant-recommender:0.1.0
```

Required runtime files under `/app/data/processed`:

- `active.json`
- the referenced `catalog-<version>.parquet`
- the referenced `catalog-<version>.manifest.json`

## Smoke Tests

```powershell
Invoke-RestMethod http://127.0.0.1:8000/api/v1/health
Invoke-RestMethod http://127.0.0.1:8000/api/v1/ready
Invoke-RestMethod http://127.0.0.1:8000/api/v1/catalog/metadata
Invoke-RestMethod http://127.0.0.1:8000/api/v1/metrics
```

Run a recommendation:

```powershell
Invoke-RestMethod `
  -Method Post `
  -Uri http://127.0.0.1:8000/api/v1/recommendations `
  -ContentType application/json `
  -Body '{"location":"Indiranagar","cuisines":["Italian"],"max_cost_for_two_inr":1200,"result_count":3}'
```

For the manual UI:

```powershell
.\.venv\Scripts\python.exe -m http.server 3000 -d frontend
```

Open `http://localhost:3000`.

## Observability

Available probes:

- `/api/v1/health`: process liveness and non-sensitive versions.
- `/api/v1/ready`: readiness; fails closed when the catalog cannot load.
- `/api/v1/metrics`: local coarse counters for requests, errors, recommendation modes, LLM validation statuses, artifact, and scoring versions.

Normal logs include request IDs, route, status, duration, response mode, candidate counts, LLM validation status, and free-text length only. They must not include raw free text, prompts, provider responses, API keys, phone numbers, or full candidate payloads.

## Rollback

Rollback requires the application image and artifact to move together unless compatibility has been tested.

1. Stop the failed deployment.
2. Repoint `active.json` or mounted artifact storage to the previous artifact pair.
3. Start the previous image tag with the previous artifact mount.
4. Verify `/api/v1/ready`, `/api/v1/catalog/metadata`, and a recommendation smoke test.
5. Record recovery duration, image tag, artifact version, and any manual intervention.

Example local rollback exercise:

```powershell
Copy-Item data\processed\active.previous.json data\processed\active.json
docker run --rm -p 8000:8000 `
  -v "${PWD}\data\processed:/app/data/processed:ro" `
  restaurant-recommender:previous
```

## Release Decision

A release is blocked by any of:

- failed automated suite;
- failed release evaluation runner;
- artifact checksum or schema incompatibility;
- exact constraint compliance below 100%;
- candidate-set or unsupported-claim violations above 0;
- privacy leakage of raw free text, secrets, prompts, phone numbers, or full payloads;
- failed readiness or rollback smoke test.
