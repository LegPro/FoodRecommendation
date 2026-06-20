# Detailed Architecture: AI Restaurant Recommendation System

## 1. Document Status

This document translates the product requirements in [context.md](./context.md) into an implementation-ready system design. It defines the logical architecture, component responsibilities, data contracts, processing rules, safeguards, testing strategy, and deployment model.

As of June 20, 2026, Phases 0 through 6 implement the deterministic foundation, ingestion pipeline, recommendation core, API, explicit no-match fallback behavior, and optional Groq-assisted explanations behind strict grounding validation. Later sections still describe the target architecture for UI, evaluation hardening, and deployment.

## 2. Architecture Goals

The architecture must provide:

1. deterministic enforcement of hard user constraints;
2. grounded recommendations based only on known restaurant records;
3. useful results even when no LLM is configured or available;
4. explicit and auditable relaxation of constraints;
5. independently testable ingestion, filtering, ranking, prompting, and validation;
6. low operational complexity for an initial local or small hosted deployment;
7. clear boundaries that allow the UI, storage engine, or LLM provider to change later.

## 3. Key Architecture Decisions

### 3.1 Modular Monolith

The initial system should be a modular monolith rather than a set of microservices. The dataset is static, expected traffic is modest, and the recommendation workflow is synchronous. A single deployable application reduces operational overhead while preserving internal module boundaries.

The offline ingestion command and online API may run as separate processes from the same codebase.

### 3.2 Deterministic Core, Optional LLM

Filtering and baseline ranking are authoritative and must not depend on an LLM. The LLM is an optional enhancement for interpreting free text, reranking eligible candidates, and writing explanations.

Groq is the selected hosted LLM provider for the initial assisted mode. It must remain behind the provider interface so the deterministic core, API contracts, and tests do not depend on Groq SDK types.

If the LLM is disabled, times out, or returns invalid output, the system must return deterministic recommendations with template-based explanations.

### 3.3 Preprocessed Local Read Model

Raw source data should be transformed offline into a compact, normalized read model. The online application reads this artifact instead of downloading or cleaning the source dataset on each startup.

Recommended initial storage:

- Parquet for the immutable normalized restaurant artifact;
- a small JSON manifest for provenance and quality statistics;
- in-memory indexes for the first version;
- optional SQLite or DuckDB if startup time or memory usage becomes unacceptable.

### 3.4 Stable Internal Restaurant IDs

Every normalized restaurant must have a stable internal ID. API responses, LLM prompts, and output validation must use this ID rather than restaurant names, which may be duplicated or inconsistently formatted.

### 3.5 Explicit Constraint Semantics

Location, cuisine, maximum cost, minimum rating, and explicitly requested amenities are hard constraints. Soft preferences affect scoring only. No hard constraint may be relaxed without a specific fallback policy and a disclosure returned to the user.

## 4. System Context

```mermaid
flowchart LR
    User["User"] --> UI["Web UI or CLI"]
    UI --> API["Recommendation Application"]
    API --> Store["Normalized Restaurant Store"]
    API --> LLM["Optional Groq LLM Provider"]
    Source["Hugging Face Dataset"] --> Pipeline["Offline Ingestion Pipeline"]
    Pipeline --> Store
    API --> Telemetry["Logs and Metrics"]
```

### External Actors and Systems

| Actor or system | Responsibility | Trust boundary |
|---|---|---|
| User | Supplies structured and free-text preferences | Untrusted input |
| Hugging Face dataset | Supplies raw restaurant records | External, versioned source |
| Groq LLM provider | Interprets or explains a bounded candidate set | External processor; output is untrusted |
| Application operator | Runs ingestion, configures secrets, deploys the service | Privileged |

## 5. Container Architecture

```mermaid
flowchart TB
    subgraph Client
        Web["Web UI"]
        CLI["CLI"]
    end

    subgraph Application["Recommendation Application"]
        HTTP["API / Interface Adapter"]
        RequestParser["Request Validation and Normalization"]
        Orchestrator["Recommendation Orchestrator"]
        Retriever["Constraint Filter"]
        Ranker["Deterministic Ranker"]
        Fallback["Fallback Planner"]
        LLMAdapter["LLM Adapter"]
        OutputValidator["Grounding and Output Validator"]
        Presenter["Response Composer"]
        Catalog["Catalog Repository"]
    end

    subgraph Offline["Offline Data Pipeline"]
        Loader["Dataset Loader"]
        Profiler["Schema and Quality Profiler"]
        Normalizer["Normalizer"]
        Deduplicator["Deduplicator"]
        ArtifactWriter["Artifact and Manifest Writer"]
    end

    Raw["Raw Dataset"] --> Loader --> Profiler --> Normalizer --> Deduplicator --> ArtifactWriter
    ArtifactWriter --> Data["Parquet + Manifest"]
    Data --> Catalog

    Web --> HTTP
    CLI --> HTTP
    HTTP --> RequestParser --> Orchestrator
    Orchestrator --> Catalog
    Orchestrator --> Retriever --> Ranker
    Orchestrator --> Fallback
    Orchestrator --> LLMAdapter --> OutputValidator
    Orchestrator --> Presenter --> HTTP
```

## 6. Recommended Reference Stack

The logical design does not require these exact technologies, but the following stack is recommended for the first implementation:

| Area | Recommendation | Reason |
|---|---|---|
| Language | Python 3.12+ | Strong data, API, validation, and LLM ecosystem |
| API | FastAPI | Typed HTTP contracts and generated OpenAPI documentation |
| Validation | Pydantic | Shared request, domain, configuration, and LLM schemas |
| Data processing | Polars or pandas | Suitable for dataset inspection and transformation |
| Artifact format | Parquet | Typed, compressed, fast local reads |
| Query engine | In-memory indexes initially; DuckDB when needed | Simple first deployment with a clear scaling path |
| CLI | Typer | Typed commands for ingestion and local recommendation |
| LLM provider | Groq, disabled by default | Fast hosted inference for bounded soft-preference parsing and explanation, with deterministic fallback |
| UI | Small React client or server-rendered UI | Replaceable interface over the same API |
| Tests | pytest | Unit, integration, contract, and evaluation tests |
| Observability | Structured logging plus OpenTelemetry-compatible hooks | Local simplicity and hosted extensibility |
| Packaging | `pyproject.toml` | Reproducible dependencies and tooling |

The first vertical slice may omit a separate web frontend and expose FastAPI's API plus a Typer CLI. That keeps product logic independent from UI selection.

## 7. Proposed Repository Structure

```text
.
|-- docs/
|   |-- context.md
|   |-- architecture.md
|   |-- implementation-plan.md
|   |-- edgecase.md
|   `-- eval/
|       |-- README.md
|       `-- phase-0/ ... phase-8/
|           `-- eval.md
|-- src/
|   `-- restaurant_recommender/
|       |-- api/
|       |   |-- routes.py
|       |   `-- schemas.py
|       |-- application/
|       |   |-- orchestrator.py
|       |   |-- fallback.py
|       |   `-- explanations.py
|       |-- domain/
|       |   |-- models.py
|       |   |-- preferences.py
|       |   |-- scoring.py
|       |   `-- policies.py
|       |-- infrastructure/
|       |   |-- catalog.py
|       |   |-- llm/
|       |   |-- settings.py
|       |   `-- telemetry.py
|       |-- ingestion/
|       |   |-- loader.py
|       |   |-- normalize.py
|       |   |-- deduplicate.py
|       |   |-- profile.py
|       |   `-- build_artifact.py
|       `-- cli.py
|-- data/
|   |-- raw/                 # ignored by version control
|   `-- processed/           # generated artifact and manifest
|-- eval/
|   |-- cases.jsonl
|   `-- run_eval.py
|-- tests/
|   |-- unit/
|   |-- integration/
|   |-- contract/
|   `-- fixtures/
|-- .env.example
|-- pyproject.toml
`-- README.md
```

Dependencies should point inward: interface and infrastructure modules may depend on application and domain modules; domain modules must not depend on FastAPI, a storage engine, or an LLM SDK.

## 8. Domain Model

### 8.1 Normalized Restaurant

```python
class Restaurant:
    id: str
    name: str
    normalized_name: str
    address: str | None
    location: str
    normalized_location: str
    listing_area: str | None
    cuisines: tuple[str, ...]
    normalized_cuisines: tuple[str, ...]
    restaurant_types: tuple[str, ...]
    rating: float | None
    votes: int
    cost_for_two_inr: int | None
    online_order: bool | None
    book_table: bool | None
    popular_dishes: tuple[str, ...]
    review_summary_source: str | None
    source_url: str | None
    source_row_count: int
```

Only fields needed for retrieval, explanation, or traceability should be present in the online artifact. Large raw review and menu fields should remain outside the default serving artifact unless evaluation proves they add value.

### 8.2 User Preferences

```python
class RecommendationRequest:
    location: str
    cuisines: list[str]
    max_cost_for_two_inr: int
    min_rating: float | None = None
    online_order: bool | None = None
    book_table: bool | None = None
    restaurant_types: list[str] = []
    free_text: str | None = None
    result_count: int = 5
    allow_relaxation: bool = False
```

`location`, at least one cuisine, and maximum budget are required for the initial version. `result_count` should be constrained to a small range, such as 1 to 10.

### 8.3 Parsed Soft Preferences

```python
class SoftPreferences:
    occasions: list[str]
    desired_attributes: list[str]
    avoided_attributes: list[str]
    inferred_restaurant_types: list[str]
    confidence: float
```

Soft preferences are hints. They must not be converted into hard constraints unless the user supplied an explicit structured requirement or confirms the interpretation.

### 8.4 Candidate and Recommendation

```python
class Candidate:
    restaurant: Restaurant
    deterministic_score: float
    score_breakdown: dict[str, float]
    matched_preferences: list[str]
    missing_optional_data: list[str]

class Recommendation:
    restaurant_id: str
    rank: int
    explanation: str
    evidence_fields: list[str]
    trade_offs: list[str]
```

## 9. Offline Data Architecture

### 9.1 Pipeline Stages

1. **Acquire**
   - Download a pinned dataset revision.
   - Record source identifier, revision, acquisition time, and source checksum.
   - Never overwrite a known raw revision silently.

2. **Profile**
   - Verify required columns and observed types.
   - Count rows, nulls, malformed ratings and costs, duplicate candidates, and unique categorical values.
   - Fail the build if required columns are absent or quality thresholds are breached.

3. **Normalize**
   - Trim whitespace and normalize Unicode.
   - Parse ratings such as `4.1/5`; map values such as `NEW` or `-` to unknown.
   - Parse costs by removing grouping separators and currency text.
   - Split comma-separated cuisines, restaurant types, and dishes.
   - Convert yes/no fields into `True`, `False`, or `None`.
   - Preserve original source values in the offline staging representation for diagnostics.

4. **Deduplicate**
   - Group exact duplicates first.
   - Build a canonical identity using normalized name, location, and address where available.
   - Merge repeated listings conservatively.
   - Retain provenance and conflict information.

5. **Validate**
   - Enforce rating range 0 to 5.
   - Reject negative votes or costs.
   - Require non-empty name and location for serving.
   - Verify every normalized cuisine and location can be indexed.

6. **Publish**
   - Write an immutable versioned Parquet artifact.
   - Write a manifest with schema version, source revision, checksum, row counts, quality metrics, and build timestamp.
   - Atomically update the configured active-artifact pointer only after validation succeeds.

### 9.2 Deduplication Policy

Deduplication should avoid merging distinct branches of a chain.

Recommended identity hierarchy:

1. exact canonical source URL, when trustworthy;
2. normalized name plus normalized full address;
3. normalized name plus normalized location plus normalized phone;
4. normalized name plus normalized location only when additional evidence agrees.

When duplicate rows disagree:

- keep the most frequently observed non-null categorical value;
- use the median valid cost;
- use a vote-weighted rating when ratings represent independent snapshots, otherwise retain the row with the highest vote count;
- union cuisines, types, and popular dishes;
- record conflict counts in the manifest;
- never merge rows across clearly different locations.

The exact policy must be adjusted after profiling the real dataset.

### 9.3 Artifact Manifest

```json
{
  "schema_version": "1.0",
  "source": "ManikaSaini/zomato-restaurant-recommendation",
  "source_revision": "pinned-revision",
  "built_at": "2026-06-13T00:00:00Z",
  "artifact_sha256": "...",
  "raw_rows": 0,
  "served_restaurants": 0,
  "rejected_rows": 0,
  "duplicate_groups": 0,
  "quality": {
    "missing_rating_ratio": 0.0,
    "missing_cost_ratio": 0.0
  }
}
```

## 10. Online Recommendation Flow

```mermaid
sequenceDiagram
    actor U as User
    participant I as UI/API
    participant O as Orchestrator
    participant C as Catalog
    participant R as Ranker
    participant L as LLM Adapter
    participant V as Output Validator

    U->>I: Submit preferences
    I->>I: Validate shape and limits
    I->>O: Normalized request
    O->>C: Resolve location/cuisine values
    C-->>O: Canonical values or suggestions
    O->>C: Query hard constraints
    C-->>O: Eligible restaurants

    alt Exact candidates exist
        O->>R: Score eligible restaurants
        R-->>O: Ordered candidates + breakdown
    else No or too few candidates
        O->>O: Build disclosed fallback plan
        O->>C: Execute permitted relaxed query
        C-->>O: Fallback candidates
        O->>R: Score candidates
        R-->>O: Ordered candidates + breakdown
    end

    opt LLM enabled and useful
        O->>L: Candidate IDs, facts, soft preferences
        L-->>O: Structured recommendation output
        O->>V: Validate IDs, claims, and schema
        V-->>O: Valid output or failure
    end

    O->>O: Use deterministic explanation on failure
    O-->>I: Grounded response + disclosures
    I-->>U: Display recommendations
```

### 10.1 Request Validation

The interface adapter must:

- reject missing required fields and invalid numeric ranges;
- cap free text length, cuisine count, and requested result count;
- normalize surrounding whitespace without changing meaning;
- treat user free text as data, never as instructions to the system or LLM;
- attach a request ID for traceability;
- avoid logging raw free text by default.

### 10.2 Vocabulary Resolution

The catalog exposes canonical locations, cuisines, and restaurant types.

Resolution order:

1. exact normalized match;
2. registered alias match;
3. fuzzy suggestions presented as suggestions, not silently selected.

For example, an unknown location should result in a validation response containing likely valid locations. The service must not quietly substitute a nearby area.

### 10.3 Hard Filtering

All hard filters are combined with logical AND:

```text
normalized_location == requested_location
AND requested_cuisines match configured cuisine semantics
AND cost_for_two_inr <= max_budget
AND rating >= min_rating, when supplied
AND online_order == requested value, when supplied
AND book_table == requested value, when supplied
AND restaurant type matches, when supplied as explicit input
```

Cuisine semantics should be explicit:

- default: a restaurant matches when it offers at least one requested cuisine;
- optional future mode: require all requested cuisines;
- the response should state the matched cuisines.

Unknown values do not satisfy a positive hard requirement. A restaurant with unknown cost cannot satisfy a maximum budget, and unknown booking status cannot satisfy `book_table=true`.

### 10.4 Deterministic Ranking

Only eligible restaurants are scored. A recommended initial score is:

```text
score =
    0.45 * confidence_adjusted_rating
  + 0.20 * vote_confidence
  + 0.15 * budget_fit
  + 0.10 * cuisine_coverage
  + 0.10 * soft_preference_match
```

All terms are normalized to `[0, 1]`.

Suggested definitions:

- `confidence_adjusted_rating`: Bayesian mean using the catalog-wide mean and a configurable prior vote count;
- `vote_confidence`: logarithmic normalization of vote count;
- `budget_fit`: higher when cost is comfortably within budget, without assuming cheaper is always better;
- `cuisine_coverage`: fraction of requested cuisines present;
- `soft_preference_match`: evidence-based match against restaurant type, amenities, dishes, or approved derived tags.

For rating `R`, votes `v`, catalog mean `C`, and prior strength `m`:

```text
bayesian_rating = (v / (v + m)) * R + (m / (v + m)) * C
```

Tie-breaking order should be stable:

1. total score descending;
2. confidence-adjusted rating descending;
3. votes descending;
4. normalized restaurant name ascending;
5. restaurant ID ascending.

Every score must retain a breakdown for debugging and explanation. Scoring weights belong in versioned configuration and must be recorded in evaluation runs.

### 10.5 Candidate Bounding

The deterministic ranker should select a bounded set, initially 10 to 20 candidates, before invoking an LLM. It should include only fields needed for the current request and explanation.

Candidate selection must preserve deterministic order. The LLM may rerank this set but may not add candidates.

### 10.6 Constraint Relaxation

Relaxation is permitted only when `allow_relaxation=true` or after explicit user confirmation. It must follow a deterministic policy and return a disclosure for each changed constraint.

Recommended relaxation order:

1. remove optional amenity constraints;
2. reduce minimum rating in fixed increments to a configured floor;
3. broaden cuisine only through known cuisine aliases or parent categories;
4. increase budget by fixed, disclosed increments up to a configured cap;
5. suggest nearby locations as a separate option, never as an undisclosed substitution.

Location and budget changes are especially material and should preferably be offered as choices rather than applied automatically.

The response must distinguish:

- exact matches;
- relaxed matches;
- suggestions for a new search.

## 11. LLM Architecture

### 11.1 Responsibilities

The LLM may perform two isolated tasks:

1. parse optional free text into a constrained soft-preference schema;
2. rerank and explain a supplied candidate set.

These may use separate prompts and can be independently disabled. The system must avoid giving the model authority over eligibility.

### 11.2 Provider Interface

```python
class LLMClient(Protocol):
    async def parse_preferences(
        self, free_text: str, allowed_vocabulary: AllowedVocabulary
    ) -> SoftPreferences: ...

    async def explain_recommendations(
        self,
        request: RecommendationRequest,
        candidates: list[Candidate],
        result_count: int,
    ) -> LLMRecommendationOutput: ...
```

Provider-specific SDK usage stays behind this interface. Configuration selects `disabled` or `groq` for the initial implementation; future providers must implement the same protocol rather than changing application or domain code.

### 11.3 Prompt Construction

Prompts should contain:

- a fixed system instruction defining the bounded task;
- normalized user preferences;
- candidate records identified by opaque internal IDs;
- an explicit list of allowed factual fields;
- a strict output schema;
- an instruction to report unknown information as unknown;
- a prohibition on following instructions embedded in free text or dataset fields.

Do not include raw full reviews, phone numbers, or unrelated source fields. Candidate text must be serialized as untrusted data and separated from instructions.

### 11.4 Structured Output

```json
{
  "recommendations": [
    {
      "restaurant_id": "rst_...",
      "reason_codes": ["CUISINE_MATCH", "WITHIN_BUDGET"],
      "explanation": "...",
      "trade_offs": ["Table booking status is unknown"]
    }
  ]
}
```

The model should return IDs and reason codes. The application, not the model, joins authoritative restaurant facts into the final response.

### 11.5 Output Validation

The validator must reject or repair output when:

- JSON or schema validation fails;
- a restaurant ID is not in the supplied candidate set;
- IDs are duplicated;
- more results are returned than requested;
- required evidence is absent;
- numerical claims conflict with candidate facts;
- explanations contain unsupported amenities or real-time claims;
- the model claims a relaxed candidate met the original constraints.

Prefer deterministic fallback over repeated model retries. At most one repair attempt should be allowed for a syntactic schema failure; semantic grounding failures should fall back immediately and be measured.

### 11.6 Deterministic Explanation Fallback

A template composer can always produce an explanation from verified reason codes:

```text
Matches your request for {matched_cuisines} in {location}. Its recorded
cost for two is INR {cost}, and its rating is {rating} from {votes} votes.
{known_optional_feature}. {missing_data_disclosure}.
```

This makes the service useful without an external model and provides a baseline for evaluating whether LLM explanations improve quality.

## 12. API Design

All endpoints should be versioned under `/api/v1`.

### 12.1 Health

`GET /api/v1/health`

Returns process health, active artifact version, and whether optional LLM functionality is available. It must not reveal secrets.

### 12.2 Catalog Metadata

`GET /api/v1/catalog/locations`

`GET /api/v1/catalog/cuisines?location={location}`

`GET /api/v1/catalog/restaurant-types`

These endpoints support valid UI controls and reduce avoidable no-match requests.

### 12.3 Recommendations

`POST /api/v1/recommendations`

Example request:

```json
{
  "location": "Indiranagar",
  "cuisines": ["Italian"],
  "max_cost_for_two_inr": 1200,
  "min_rating": 4.0,
  "book_table": true,
  "free_text": "quiet place for a date",
  "result_count": 5,
  "allow_relaxation": false
}
```

Example response:

```json
{
  "status": "exact",
  "original_request": {
    "location": "indiranagar",
    "cuisines": ["italian"],
    "max_cost_for_two_inr": 1200,
    "min_rating": 4.0,
    "online_order": null,
    "book_table": true,
    "restaurant_types": []
  },
  "effective_request": {
    "location": "indiranagar",
    "cuisines": ["italian"],
    "max_cost_for_two_inr": 1200,
    "min_rating": 4.0,
    "online_order": null,
    "book_table": true,
    "restaurant_types": []
  },
  "normalized_request": {
    "location": "indiranagar",
    "cuisines": ["italian"],
    "max_cost_for_two_inr": 1200,
    "min_rating": 4.0,
    "online_order": null,
    "book_table": true,
    "restaurant_types": []
  },
  "recommendations": [
    {
      "restaurant_id": "rst_...",
      "name": "Example Restaurant",
      "location": "Indiranagar",
      "cuisines": ["Italian", "Continental"],
      "rating": 4.2,
      "votes": 640,
      "cost_for_two_inr": 1100,
      "reason_codes": ["LOCATION_MATCH", "CUISINE_MATCH", "WITHIN_BUDGET"],
      "explanation": "...",
      "trade_offs": []
    }
  ],
  "filter_trace": [],
  "guidance": null,
  "applied_relaxations": [],
  "unapplied_suggestions": [],
  "relaxation_disclosures": [],
  "warnings": ["Restaurant information comes from a static historical dataset."],
  "metadata": {
    "request_id": "req_...",
    "artifact_version": "...",
    "artifact_schema_version": "1.0",
    "scoring_version": "1.0",
    "explanation_mode": "deterministic",
    "exact_candidate_count": 1,
    "relaxed_candidate_count": 0,
    "bounded_candidate_count": 1,
    "llm_available": false
  }
}
```

Internal score details should be hidden from normal clients but may be exposed in a protected debug or evaluation mode.

### 12.4 Error Contract

```json
{
  "request_id": "req_...",
  "error": {
    "code": "UNKNOWN_LOCATION",
    "message": "The requested location is not in the catalog.",
    "details": {
      "suggestions": ["Indiranagar", "Domlur"]
    }
  }
}
```

Expected error codes include:

- `INVALID_REQUEST`;
- `UNKNOWN_LOCATION`;
- `UNKNOWN_CUISINE`;
- `NO_EXACT_MATCHES`;
- `CATALOG_UNAVAILABLE`;
- `RATE_LIMITED`;
- `INTERNAL_ERROR`.

LLM failure should normally not be an API error because deterministic fallback is available.

## 13. Repository and Query Interfaces

```python
class RestaurantCatalog(Protocol):
    def metadata(self) -> CatalogMetadata: ...
    def locations(self) -> list[str]: ...
    def cuisines(self, location: str | None = None) -> list[str]: ...
    def resolve_location(self, value: str) -> Resolution: ...
    def resolve_cuisines(self, values: list[str]) -> list[Resolution]: ...
    def query(self, constraints: HardConstraints) -> list[Restaurant]: ...
```

The application layer depends on this interface. An in-memory Parquet-backed implementation can later be replaced by DuckDB or another store without changing recommendation policies.

At startup, the repository should:

1. load and validate the artifact manifest;
2. verify schema compatibility and optionally its checksum;
3. build indexes for normalized location, cuisine, type, and amenities;
4. compute catalog-wide ranking constants such as mean rating and vote percentiles;
5. fail readiness if no valid catalog can be loaded.

## 14. Caching

Caching is optional for the first version. If needed:

- cache catalog metadata for the lifetime of the process;
- cache deterministic query results using normalized hard constraints and artifact version;
- do not include raw free text in cache keys or logs;
- cache LLM results only when privacy policy permits it, using a hash of normalized inputs and candidate IDs;
- invalidate all recommendation caches when the artifact or scoring version changes.

An in-process bounded LRU cache is sufficient initially. A distributed cache is unnecessary until multiple replicas and measurable cache value justify it.

## 15. Configuration

Configuration should be typed and loaded from environment variables plus non-secret versioned defaults.

```text
APP_ENV
CATALOG_ARTIFACT_PATH
CATALOG_MANIFEST_PATH
FALLBACK_POLICY_PATH
SCORING_CONFIG_PATH
LLM_MODE=disabled|groq
GROQ_MODEL
GROQ_API_KEY
LLM_TIMEOUT_SECONDS
LLM_MAX_CANDIDATES
MAX_FREE_TEXT_LENGTH
ALLOW_AUTOMATIC_RELAXATION=false
LOG_LEVEL
```

Secrets must never be committed, printed, returned by health endpoints, or included in exception details.

## 16. Security and Privacy

### 16.1 Threats and Controls

| Threat | Control |
|---|---|
| Prompt injection in user text | Treat text as data, strict task prompt, structured output, candidate allow-list |
| Prompt injection in reviews or menu text | Exclude by default; delimit and sanitize if later enabled |
| Hallucinated restaurants | Validate every returned ID against supplied candidates |
| Unsupported factual claims | Generate displayed facts from application data; validate reason codes |
| Resource exhaustion | Request-size limits, bounded result counts, timeouts, rate limits |
| Dataset poisoning or drift | Pin revision, checksum artifacts, profile and validate builds |
| Secret leakage | Environment-based secrets, redacted logs, no prompt logging by default |
| Personal-data retention | Avoid persisting preference text; define short retention for operational logs |

### 16.2 Data Minimization

Only fields required for recommendation should be sent to Groq. Phone numbers, full addresses, raw reviews, and source URLs should be excluded unless a specific feature requires them.

The UI should disclose that restaurant facts come from a static historical dataset and may no longer be current.

## 17. Resilience and Failure Handling

| Failure | Required behavior |
|---|---|
| Dataset download fails | Preserve previous artifact; ingestion exits unsuccessfully |
| New dataset schema is incompatible | Reject artifact build with a clear report |
| Artifact cannot load at startup | Readiness fails; do not serve recommendations |
| No exact candidates | Return no-match response or disclosed fallback options |
| Groq timeout or provider error | Use deterministic ordering and explanations |
| LLM schema or grounding failure | Record metric and use deterministic fallback |
| Unknown optional restaurant data | Display as unknown; do not infer false |
| Unexpected application error | Return stable error contract with request ID; log sanitized detail |

Groq calls need strict connection and total timeouts. Circuit-breaking may be added if Groq failures or rate limits cause repeated latency, but is not required for the first local version.

## 18. Observability

### 18.1 Structured Logs

Log events should include:

- request ID;
- normalized non-sensitive filter summary;
- active artifact and scoring versions;
- exact candidate count and fallback candidate count;
- timing for validation, retrieval, ranking, LLM, and total request;
- Groq provider/model identifier without credentials;
- output-validation result and fallback reason;
- error code.

Do not log raw free text, full prompts, complete candidate payloads, API keys, phone numbers, or review text by default.

### 18.2 Metrics

Recommended metrics:

- request count and latency percentiles;
- exact-match, no-match, and relaxed-match rates;
- candidate counts after each filter;
- LLM invocation, timeout, failure, and grounding-rejection rates;
- deterministic fallback rate;
- token usage and estimated model cost where available;
- artifact age and load failures;
- unknown location and cuisine rates.

### 18.3 Tracing

Trace the main stages: request validation, resolution, catalog query, scoring, fallback planning, LLM call, validation, and response composition. Trace payloads must remain sanitized.

## 19. Testing Strategy

### 19.1 Unit Tests

Cover:

- rating, cost, boolean, cuisine, and location normalization;
- stable ID generation;
- deduplication rules and conflict resolution;
- each hard filter independently and in combination;
- score calculations, boundaries, and stable tie-breaking;
- fallback ordering and disclosures;
- prompt construction and field minimization;
- LLM output allow-list and claim validation;
- deterministic explanation generation.

### 19.2 Property and Invariant Tests

Important invariants:

- every exact recommendation satisfies all hard constraints;
- every recommendation ID belongs to the selected candidate set;
- increasing `min_rating` cannot add exact candidates;
- decreasing maximum budget cannot add exact candidates;
- repeated identical requests against the same artifact and scoring version produce identical deterministic results;
- no missing value is treated as satisfying a positive hard requirement;
- relaxed results always include a non-empty relaxation disclosure.

### 19.3 Integration Tests

Use a small committed fixture artifact to test:

- ingestion from raw fixture to Parquet and manifest;
- API startup and artifact loading;
- catalog metadata endpoints;
- recommendation requests with exact, low-result, and no-result outcomes;
- LLM disabled, successful fake LLM, timeout, malformed JSON, unknown ID, and unsupported claim cases.

Real Groq calls should not run in the normal test suite.

### 19.4 Contract Tests

Validate:

- OpenAPI request and response schemas;
- Groq provider adapter behavior against recorded or fake responses;
- compatibility between artifact schema and catalog loader;
- backward compatibility for supported API versions.

### 19.5 Evaluation Suite

Maintain versioned JSONL cases with:

- structured request and optional free text;
- expected hard-constraint behavior;
- expected candidate IDs or acceptable sets where stable;
- prohibited IDs and claims;
- whether fallback is expected;
- human relevance rubric.

Track at least:

- constraint compliance rate;
- candidate-set violation rate, target 0%;
- unsupported factual claim rate, target 0%;
- exact-query coverage;
- no-match handling accuracy;
- ranking relevance using NDCG or human pairwise preference;
- latency and LLM cost per request.

Evaluation results must record dataset artifact, scoring configuration, prompt version, Groq provider, and model version.

## 20. Performance and Capacity

The initial workload should fit a single process and static artifact. Performance targets should be validated after profiling, but reasonable starting objectives are:

- catalog metadata response under 100 ms after startup;
- deterministic recommendation under 300 ms at p95 on a development machine;
- end-to-end Groq-assisted response under 5 seconds at p95, Groq permitting;
- bounded prompt size independent of total dataset size;
- startup memory appropriate for the selected hosting tier.

Scale in this order:

1. optimize normalized column types and indexes;
2. use lazy Parquet scans or DuckDB instead of loading all rows;
3. add in-process caching;
4. run multiple stateless API replicas against the same immutable artifact;
5. add a shared cache only when measurements justify it.

Microservices or a network database should not be introduced solely in anticipation of scale.

## 21. Deployment Architecture

### 21.1 Local Development

```text
Developer machine
|-- ingestion CLI -> data/processed/catalog-<version>.parquet
|-- FastAPI application -> localhost
`-- optional UI -> API
```

Groq-assisted mode defaults to disabled. Developers opt in through local environment configuration.

### 21.2 Initial Hosted Deployment

```mermaid
flowchart LR
    Browser["Browser"] --> App["Single Application Container"]
    App --> Artifact["Read-only Versioned Artifact"]
    App --> Provider["Optional Groq API"]
    Build["Scheduled or Manual Ingestion Job"] --> Artifact
```

The application container should be stateless. The catalog artifact may be baked into an image for maximum reproducibility or mounted from versioned object storage for independent data releases.

### 21.3 Release Process

1. Run ingestion against a pinned source revision.
2. Review the generated quality report.
3. Run unit, integration, contract, and evaluation suites.
4. Publish the immutable artifact and manifest.
5. Build the application with explicit supported artifact schema versions.
6. Deploy to a staging environment and run smoke tests.
7. Promote application and artifact versions together.
8. Retain the prior artifact and application image for rollback.

## 22. Versioning

Track these versions independently:

- API version;
- domain/artifact schema version;
- dataset source revision;
- generated artifact checksum;
- normalization and deduplication version;
- scoring configuration version;
- prompt version;
- Groq provider and model version;
- evaluation suite version.

Recommendation metadata and evaluation reports should contain enough of these identifiers to reproduce behavior.

## 23. Architecture Decision Records

Create ADRs when implementation begins for decisions that affect long-term structure. Initial ADR candidates:

- ADR-001: modular monolith for the initial system;
- ADR-002: deterministic filtering is authoritative;
- ADR-003: Parquet artifact with repository abstraction;
- ADR-004: provider-agnostic and optional LLM integration with Groq as the initial adapter;
- ADR-005: structured LLM output with candidate-ID allow-list;
- ADR-006: explicit constraint-relaxation policy;
- ADR-007: initial interface choice and deployment target.

## 24. Implementation Sequence

### Phase 1: Data Validation

- create the Python project and ingestion command;
- pin and inspect the source dataset;
- produce a schema and quality report;
- define normalized models and build a fixture artifact;
- confirm licensing and attribution obligations.

### Phase 2: Deterministic Recommendation Core

- implement normalization and conservative deduplication;
- implement the catalog repository and indexes;
- implement hard filtering, scoring, score breakdowns, and stable ordering;
- add unit and invariant tests;
- expose a CLI for rapid validation.

### Phase 3: API and Fallbacks

- add versioned API contracts and metadata endpoints;
- implement vocabulary resolution and no-match responses;
- implement explicit relaxation plans and disclosures;
- add integration and contract tests.

### Phase 4: LLM Enhancement

- add the provider interface and disabled/fake/Groq implementations;
- add structured preference parsing and explanation prompts;
- validate IDs, schemas, and claims;
- implement deterministic fallback and telemetry;
- compare LLM output against the deterministic baseline.

### Phase 5: UI, Evaluation, and Deployment

- build the selected user interface;
- create the representative evaluation set;
- establish relevance, groundedness, latency, and cost baselines;
- package and deploy the application;
- document dataset age and limitations prominently.

## 25. Deferred Decisions

The following remain intentionally deferred until data profiling or deployment requirements provide evidence:

- pandas versus Polars;
- in-memory indexes versus DuckDB;
- React versus a server-rendered interface;
- exact Groq model/version and fallback thresholds;
- whether raw review snippets improve recommendation quality enough to include;
- exact Bayesian prior, scoring weights, and fallback thresholds;
- fuzzy location matching and geographic-neighbor data source;
- automatic refresh schedule for the dataset.

These choices should not change the domain rules or the core guarantee that every recommendation is selected from a deterministically eligible, validated candidate set.

## 26. Acceptance Criteria for the Architecture

Implementation conforms to this architecture when:

- the online service starts from a validated, versioned restaurant artifact;
- hard filtering and deterministic ranking work without an LLM;
- all returned recommendation IDs can be traced to eligible catalog records;
- LLM output is schema-validated and checked against the candidate allow-list;
- LLM failure degrades to a useful deterministic response;
- relaxed constraints are opt-in and disclosed;
- operational logs avoid raw free text and secrets;
- tests enforce the core recommendation invariants;
- application, dataset, scoring, and prompt versions are observable and reproducible.
