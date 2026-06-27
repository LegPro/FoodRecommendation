# Restaurant Recommender

An AI-assisted restaurant recommendation project built around deterministic filtering and optional, grounded LLM explanations. Product context and technical decisions live in [`docs/`](./docs/).

Phases 0 through 6 are implemented: the foundation is reproducible, the pinned source has been profiled, a deterministic ingestion pipeline builds a validated Parquet catalog, the CLI can serve recommendations, a versioned FastAPI service exposes the deterministic core through stable HTTP contracts, no-match responses support explicit suggestions plus permissioned constraint relaxation, and optional Groq-assisted explanations are validated behind a deterministic fallback.

## Requirements

- Python 3.12
- `venv` and pip

## Setup

PowerShell:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.lock
.\.venv\Scripts\python.exe -m pip install --no-build-isolation --no-deps -e .
```

POSIX shell:

```bash
python -m venv .venv
./.venv/bin/python -m pip install -r requirements.lock
./.venv/bin/python -m pip install --no-build-isolation --no-deps -e .
```

Copy `.env.example` to `.env` only when local overrides are needed. Never commit `.env` or provider credentials. Default settings require no secrets and keep LLM integration disabled.

## Quality Commands

Run these with the virtual environment's Python executable:

```powershell
python -m ruff format --check .
python -m ruff check .
python -m mypy
python -m pytest
```

Apply formatting with:

```powershell
python -m ruff format .
```

The normal test suite uses synthetic fixtures and must not access the production dataset or an LLM provider.

## CLI

After installation:

```powershell
restaurant-recommender status
restaurant-recommender data source-info
restaurant-recommender data acquire
restaurant-recommender data verify-source
restaurant-recommender data profile --output docs/reports/phase-1/dataset-profile.json
restaurant-recommender data build
restaurant-recommender data validate
restaurant-recommender data inspect <restaurant-id>
restaurant-recommender catalog metadata
restaurant-recommender catalog locations
restaurant-recommender catalog cuisines --location Indiranagar
restaurant-recommender recommend --location Indiranagar --cuisine Italian --max-cost 1200 --min-rating 4.0 --count 3
```

`data acquire` downloads the pinned revision into the ignored raw-data directory, verifies its exact size and SHA-256, and publishes it atomically. The profile command emits aggregate, sanitized evidence and never includes raw reviews or phone numbers.

`data build` verifies the pinned source, normalizes and conservatively deduplicates records, validates the serving schema, and atomically activates a content-addressed Parquet artifact. `data validate` checks the active manifest, checksum, schema, IDs, and ranges. Generated artifacts remain under the ignored `data/processed/` directory.

`recommend` loads the active artifact, resolves exact vocabulary and aliases, applies hard filters with AND semantics, ranks eligible restaurants deterministically, and prints reason codes, score breakdowns, traceable versions, and the static-dataset warning.

## API

The Phase 4 FastAPI app factory is `restaurant_recommender.api:create_app`. Public routes are versioned under `/api/v1`:

- `GET /api/v1/health`
- `GET /api/v1/ready`
- `GET /api/v1/catalog/metadata`
- `GET /api/v1/catalog/locations`
- `GET /api/v1/catalog/cuisines?location=Indiranagar`
- `GET /api/v1/catalog/restaurant-types`
- `POST /api/v1/recommendations`

Use an ASGI server such as uvicorn for local manual serving:

```powershell
uvicorn "restaurant_recommender.api:create_app" --factory --reload
```

The normal test suite uses FastAPI's in-process test client and does not require a running server.

Recommendation responses include a response mode (`exact`, `relaxed`, `suggestions`, or `no_match`), original and effective request summaries, applied relaxation records, unapplied suggestions, LLM metadata, and static dataset warnings. Relaxations are never applied unless the request sets `allow_relaxation=true`; Groq assistance is optional and cannot add restaurants outside the deterministic candidate set.

## Manual Frontend

A basic Phase 7 manual-test frontend lives in [frontend/](./frontend/). It requires no build step.

Start the API:

```powershell
.\.venv\Scripts\python.exe -m uvicorn "restaurant_recommender.api:create_app" --factory --reload --port 8000
```

Serve the frontend:

```powershell
.\.venv\Scripts\python.exe -m http.server 3000 -d frontend
```

Open `http://localhost:3000` or `http://127.0.0.1:3000`. The UI supports exact searches, no-match suggestions, authorized relaxation, unknown vocabulary suggestions, visible stale-data warnings, and LLM fallback metadata for manual testing.

## Streamlit Deployment

Streamlit deployment uses [streamlit_app.py](./streamlit_app.py) as the app entrypoint and [requirements.txt](./requirements.txt) for Streamlit Cloud dependency installation.
Public Streamlit deployments default to `STREAMLIT_CATALOG_MODE=huggingface`, which downloads the pinned Hugging Face CSV into runtime storage and builds the full validated catalog without committing the raw CSV or generated full artifact. Set `STREAMLIT_CATALOG_MODE=demo` to use the tiny committed synthetic catalog under `data/streamlit-demo/`. Private deployments can override `ACTIVE_ARTIFACT_POINTER` to `data/processed/active.json` when the processed artifact is available.

Local run after installing Streamlit dependencies:

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m streamlit run streamlit_app.py
```

Deployment details, secrets, artifact handling, and rollback notes are in [deploymentPlan.md](./deploymentPlan.md).

## Release Evaluation

Phase 8 local release gates can be run with:

```powershell
.\.venv\Scripts\python.exe eval\run_eval.py
```

This writes release reports under `docs/reports/phase-8/`. Packaging and rollback guidance is in [docs/operations.md](./docs/operations.md), and the security/privacy baseline is in [docs/security-privacy-review.md](./docs/security-privacy-review.md).

## Documentation

- [Project context](./docs/context.md)
- [Architecture](./docs/architecture.md)
- [Implementation plan](./docs/implementation-plan.md)
- [Edge cases](./docs/edgecase.md)
- [Phase evaluations](./docs/eval/README.md)
- [Architecture decisions](./docs/adr/README.md)

## Dependency Updates

`pyproject.toml` contains supported dependency ranges. `requirements.lock` records the exact environment used by CI. To intentionally update it:

1. Create a clean virtual environment.
2. Install `.[dev]` from `pyproject.toml`.
3. Run all quality checks.
4. Generate the lock with `python -m pip freeze --exclude-editable > requirements.lock`.
5. Reinstall from the lock in another clean environment and rerun all checks.
