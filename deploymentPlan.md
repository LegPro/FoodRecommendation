# Streamlit Deployment Plan

## 1. Objective

Deploy the restaurant recommender as a Streamlit application that users can access through a browser. The deployed app must preserve the project's core guarantees:

- deterministic hard-filtering remains authoritative;
- no restaurant is invented by an LLM;
- Groq is optional and disabled unless credentials are configured;
- no-match and relaxed responses clearly disclose constraint changes;
- restaurant facts are loaded from a validated, versioned catalog artifact;
- static historical-data limitations remain visible to users.

## 2. Recommended Deployment Shape

Use a single Streamlit app process for the first deployment.

```text
Streamlit UI
  |
  v
Application services in src/restaurant_recommender/
  |
  v
Validated local Parquet catalog + manifest
  |
  v
Optional Groq provider
```

For Streamlit Community Cloud, avoid running the FastAPI server separately. Instead, the Streamlit app should import and call the existing application services directly:

- `ParquetRestaurantCatalog`
- `load_scoring_config`
- `load_fallback_policy`
- `recommend_with_fallback`
- optional `assist_recommendations`

This avoids multi-process hosting complexity and fits Streamlit's single-app runtime model.

## 3. Implemented Code Additions

### 3.1 Streamlit Runtime Dependency

Streamlit is declared in `pyproject.toml`, and `requirements.txt` is provided for Streamlit Cloud:

```text
-r requirements.lock
-e .
streamlit>=1.40,<2
```

Regenerate `requirements.lock` after installing dependencies in a clean environment when package installation is available:

```powershell
python -m pip install ".[dev]"
python -m pip freeze --exclude-editable > requirements.lock
```

### 3.2 Streamlit App Entrypoint

The app entrypoint is `streamlit_app.py`.

The app should:

1. load settings from environment and Streamlit secrets;
2. cache catalog, scoring config, and fallback policy with `st.cache_resource`;
3. render structured controls for location, cuisine, budget, rating, amenities, restaurant type, free text, count, and relaxation consent;
4. call `recommend_with_fallback`;
5. optionally call the Groq-assisted path only if `LLM_MODE=groq`;
6. render exact, relaxed, suggestions, and no-match responses;
7. show original/effective request, applied relaxations, warnings, and LLM metadata;
8. never render raw HTML from API/model/user text.

It loads runtime dependencies with `st.cache_resource`, calls `recommend_with_fallback`, and renders deterministic, relaxed, suggestions, and no-match responses.

### 3.3 Optional: Keep FastAPI For Local API Testing

The existing FastAPI app can remain for local API/manual tests. The Streamlit deployment does not need to expose it.

## 4. Artifact Strategy

The app requires an active catalog pointer and artifact pair. Public deployments default to
runtime Hugging Face mode:

```toml
STREAMLIT_CATALOG_MODE = "huggingface"
STREAMLIT_RUNTIME_DATA_DIR = "/tmp/foodrecommendation"
```

In this mode, Streamlit downloads the pinned Hugging Face CSV into runtime storage and builds
the validated Parquet catalog there. The raw CSV and generated full artifact are not committed
to GitHub.

The committed synthetic demo catalog remains available for quick or low-resource deployments:

```toml
STREAMLIT_CATALOG_MODE = "demo"
```

Private deployments can override `ACTIVE_ARTIFACT_POINTER` to use the generated real catalog:

```text
data/processed/active.json
data/processed/catalog-<version>.parquet
data/processed/catalog-<version>.manifest.json
```

Current artifact:

```text
artifact_version: 341f95c24fd4af22
artifact_schema_version: 1.0
served_restaurants: 12460
```

### Important Dataset Constraint

The source dataset has restrictive or unclear redistribution terms. Do not publish raw data or generated artifacts publicly unless the license/permission question is resolved.

Choose one of these options:

| Option | Use when | Notes |
|---|---|---|
| Private Streamlit app with private repo | Internal/manual deployment | Most practical for current project state |
| Build artifact during deployment | Source access and license allow it | Streamlit startup may be slow; source file is large |
| Store artifact in private object storage | Production-like deployment | App downloads checksum-pinned artifact at startup |
| Commit tiny demo artifact only | Public demo | Use synthetic fixture data, not real Zomato artifact |

Recommended first deployment: private Streamlit app using the existing processed artifact, with the repository and app visibility restricted.

## 5. Streamlit Secrets And Environment

Streamlit Community Cloud uses `.streamlit/secrets.toml` or dashboard secrets. Do not commit real secrets.

Required deterministic settings:

```toml
APP_ENV = "production"
LLM_MODE = "disabled"
STREAMLIT_CATALOG_MODE = "huggingface"
STREAMLIT_RUNTIME_DATA_DIR = "/tmp/foodrecommendation"
ACTIVE_ARTIFACT_POINTER = "data/streamlit-demo/active.json"
SCORING_CONFIG_PATH = "config/scoring.v1.json"
VOCABULARY_ALIASES_PATH = "config/vocabulary-aliases.v1.json"
FALLBACK_POLICY_PATH = "config/fallback-policy.v1.json"
```

Optional Groq-assisted settings:

```toml
LLM_MODE = "groq"
GROQ_MODEL = "selected-groq-model"
GROQ_API_KEY = "..."
LLM_TIMEOUT_SECONDS = 15
LLM_MAX_CANDIDATES = 20
```

Groq should remain disabled by default until value, latency, and cost gates pass.

## 6. Deployment Steps

### Step 1: Prepare Repository

1. Add `streamlit_app.py`.
2. Add Streamlit dependency to `pyproject.toml`.
3. Regenerate `requirements.lock`.
4. Ensure `config/*.json` files are committed.
5. Decide artifact strategy:
   - private committed processed artifact;
   - private object storage download;
   - synthetic demo artifact.

### Step 2: Local Streamlit Smoke Test

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.lock
.\.venv\Scripts\python.exe -m pip install --no-build-isolation --no-deps -e .
.\.venv\Scripts\streamlit.exe run streamlit_app.py
```

Validate:

- catalog loads;
- exact recommendation works;
- impossible request returns suggestions;
- authorized relaxation shows disclosures;
- unknown location/cuisine shows suggestions;
- historical-data warning is visible;
- Groq disabled mode still works.

### Step 3: Streamlit Cloud Setup

1. Push the repository to GitHub.
2. In Streamlit Community Cloud, create a new app.
3. Select:
   - repository;
   - branch;
   - main file path: `streamlit_app.py`.
4. Add secrets in Streamlit dashboard. Use `STREAMLIT_CATALOG_MODE=huggingface` for the full
   pinned public dataset, `STREAMLIT_CATALOG_MODE=demo` for the synthetic sample, or
   `ACTIVE_ARTIFACT_POINTER=data/processed/active.json` only when the private processed artifact
   is available.
5. Deploy.

### Step 4: Post-Deploy Smoke Test

Run these journeys manually:

| Journey | Expected result |
|---|---|
| `Indiranagar`, `Italian`, INR `1200` | `exact` recommendations |
| `Indiranagar`, `Italian`, INR `10`, relaxation off | `suggestions`, no restaurants |
| same impossible request, relaxation on | `relaxed`, disclosed budget change |
| unknown location | validation message with suggestions |
| rare cuisine with high count | exact low-result response without fill relaxation |
| Groq disabled | deterministic explanations and `llm_used=false` |

## 7. UI Requirements For Streamlit App

The Streamlit UI should include:

- location selectbox populated from catalog values;
- cuisine multiselect filtered by location;
- typed override fields for unknown-value testing;
- budget input labelled as approximate cost for two people;
- optional minimum rating;
- optional online-order and table-booking selectors;
- restaurant-type multiselect;
- bounded free-text preference box;
- result count selector;
- explicit relaxation consent checkbox;
- clear result mode badge;
- original/effective request summary;
- relaxation disclosure panel;
- suggestions panel;
- historical-data warning;
- LLM status/validation metadata.

Unknown values should be rendered as `Unknown`, never as zero or false.

## 8. Security And Privacy Controls

Required controls:

- do not log raw free text;
- do not display stack traces to users;
- do not expose `.env`, secrets, Groq API key, local paths, phone numbers, raw reviews, or full prompts;
- keep Groq payload minimized;
- keep LLM output validation enabled;
- keep artifact checksum validation enabled;
- avoid `unsafe_allow_html=True` unless content is static and reviewed.

For public deployment, add:

- clear dataset-age disclaimer;
- license/attribution notice;
- rate/cost monitoring if Groq is enabled;
- restricted app visibility if using the real processed artifact.

## 9. Release Gates

Before Streamlit deployment:

```powershell
.\.venv\Scripts\ruff.exe check .
.\.venv\Scripts\ruff.exe format --check .
.\.venv\Scripts\mypy.exe src tests
.\.venv\Scripts\pytest.exe
.\.venv\Scripts\python.exe eval\run_eval.py
```

Required thresholds:

- tests pass;
- release evaluation passes;
- exact constraint compliance: 100%;
- candidate-set violation rate: 0;
- unsupported factual claim rate: 0;
- relaxation disclosure accuracy: 100%;
- no raw free text or secrets in logs;
- Streamlit smoke journeys pass.

## 10. Monitoring

Streamlit Community Cloud has limited observability. Track at minimum:

- app startup success/failure;
- catalog artifact version shown in UI;
- response mode counts if lightweight in-session counters are added;
- Groq failures and fallback rate if enabled;
- user-visible errors from no catalog, no artifact, or invalid config.

Do not track raw free-text preferences or full restaurant payloads.

## 11. Rollback Plan

Rollback is Git-based for Streamlit Cloud.

1. Keep the last known good commit SHA.
2. Keep the last known good artifact version and checksum.
3. If deployment fails, redeploy the previous commit from Streamlit Cloud.
4. If artifact changed, restore the previous `active.json` and referenced artifact pair.
5. Re-run smoke journeys.

Rollback must restore both application code and artifact if compatibility is uncertain.

## 12. Known Risks

| Risk | Impact | Mitigation |
|---|---|---|
| Real processed artifact may not be legally redistributable | Public deployment risk | Use private app or synthetic demo artifact |
| Artifact size may exceed Streamlit limits | Deployment/startup failure | Use private object storage or smaller demo artifact |
| Groq cost/latency | Slow or costly responses | Keep disabled by default |
| Streamlit single-process runtime | No separate FastAPI service | Import application services directly |
| Dependency drift | Reproducibility risk | Deploy from `requirements.lock` |
| Cold startup time | Slow first load | Cache catalog with `st.cache_resource` |

## 13. Initial Deployment Decision

Recommended path:

```text
Private Streamlit app
LLM disabled
Direct in-process application service calls
Validated processed artifact mounted/available privately
Manual smoke testing before sharing
```

Public demo should wait until the dataset licensing question is resolved or a synthetic demo artifact is created.
