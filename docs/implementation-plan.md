# Phase-Wise Implementation Plan

## 1. Purpose

This document defines the implementation sequence for the AI restaurant recommendation system described in [context.md](./context.md) and [architecture.md](./architecture.md). Project-wide exceptional behavior is defined in [edgecase.md](./edgecase.md), and phase promotion criteria are indexed in [eval/README.md](./eval/README.md).

It converts the proposed architecture into ordered, testable work packages. Each phase has prerequisites, tasks, deliverables, validation activities, and an exit gate. A later phase should not begin until the required guarantees of the preceding phase are demonstrated.

The plan intentionally avoids calendar estimates because team size and delivery environment have not yet been selected. Groq is the selected LLM provider for optional assisted mode; the exact Groq model should be finalized during Phase 6 evaluation.

## 2. Delivery Principles

The implementation must follow these rules throughout all phases:

1. **The deterministic core is authoritative.** An LLM never decides whether a restaurant satisfies hard constraints.
2. **The application must work without an LLM.** LLM integration is an optional enhancement and has a deterministic fallback.
3. **Every recommendation is traceable.** Returned restaurant IDs must map to records in the active catalog artifact.
4. **Unknown data remains unknown.** Missing values must not be interpreted as positive or negative facts.
5. **Relaxation is explicit.** A changed hard constraint requires user permission and a response disclosure.
6. **Data is validated before serving.** The online application must load only versioned artifacts that pass schema and quality checks.
7. **Tests grow with the product.** Every phase adds the tests needed to protect its behavior before later layers depend on it.
8. **External text is untrusted.** User text, dataset text, and LLM output must be bounded and validated.

## 3. Target Technology Baseline

Unless Phase 1 discovers a blocking constraint, use the architecture's reference stack:

| Area | Initial choice |
|---|---|
| Runtime | Python 3.12 or newer |
| Packaging | `pyproject.toml` |
| API | FastAPI |
| Data and request models | Pydantic |
| CLI | Typer |
| Tests | pytest |
| Processed data | Parquet plus JSON manifest |
| Query strategy | In-memory catalog indexes initially |
| LLM mode | Disabled by default, Groq adapter added in Phase 6 |

The following choices remain gated decisions:

- Polars versus pandas: decide after profiling representative source operations in Phase 1.
- In-memory catalog versus DuckDB: decide after measuring startup time and memory in Phase 3.
- Web UI technology: decide before Phase 7.
- Groq model/version: decide during Phase 6 against deterministic baseline quality, latency, and cost.
- Hosted deployment target: decide before Phase 8.

## 4. Phase Overview

| Phase | Outcome | Depends on | Evaluation |
|---|---|---|---|
| 0. Project Foundation | Reproducible project skeleton and quality tooling | None | [Phase 0 eval](./eval/phase-0/eval.md) |
| 1. Dataset Discovery and Decisions | Verified schema, quality profile, license notes, and accepted data model | Phase 0 | [Phase 1 eval](./eval/phase-1/eval.md) |
| 2. Ingestion and Artifact Pipeline | Validated, versioned Parquet catalog and manifest | Phase 1 | [Phase 2 eval](./eval/phase-2/eval.md) |
| 3. Deterministic Recommendation Core | Tested filtering, ranking, explanations, and CLI | Phase 2 | [Phase 3 eval](./eval/phase-3/eval.md) |
| 4. API and Catalog Service | Versioned HTTP API over the deterministic core | Phase 3 | [Phase 4 eval](./eval/phase-4/eval.md) |
| 5. No-Match and Constraint Relaxation | Explicit fallback behavior and vocabulary resolution | Phase 4 | [Phase 5 eval](./eval/phase-5/eval.md) |
| 6. LLM Enhancement | Optional, grounded LLM parsing and explanations with safe fallback | Phase 5 | [Phase 6 eval](./eval/phase-6/eval.md) |
| 7. User Interface | Usable end-to-end recommendation workflow | Phase 5; Phase 6 optional | [Phase 7 eval](./eval/phase-7/eval.md) |
| 8. Evaluation, Hardening, and Deployment | Measured, secured, documented, deployable release | Phases 6 and 7 | [Phase 8 eval](./eval/phase-8/eval.md) |

Phase 7 can begin against deterministic responses while Phase 6 is underway, provided the Phase 5 API contract is stable.

## 5. Global Definition of Done

A task is complete only when:

- code follows the dependency boundaries in `architecture.md`;
- public behavior has automated tests;
- type checking, linting, and tests pass locally;
- errors are handled through stable domain or API contracts;
- no secrets, raw datasets, generated artifacts, or private user text are committed accidentally;
- relevant documentation and configuration examples are updated;
- generated behavior is deterministic where the architecture requires it;
- logs do not expose raw free text, prompts, API keys, phone numbers, or review content.

## 6. Phase 0: Project Foundation

### Objective

Create a reproducible Python project with the module boundaries, developer commands, and automated quality checks required by all later work.

### Prerequisites

None.

### Tasks

#### P0.1 Create the repository structure

Create:

```text
src/restaurant_recommender/
|-- api/
|-- application/
|-- domain/
|-- infrastructure/
|-- infrastructure/llm/
`-- ingestion/

tests/
|-- unit/
|-- integration/
|-- contract/
`-- fixtures/

data/
|-- raw/
`-- processed/

eval/
docs/adr/
```

Add package initializers only where required by the chosen Python packaging layout.

#### P0.2 Configure packaging and dependencies

Create `pyproject.toml` with:

- project metadata and supported Python version;
- runtime dependency groups;
- development and test dependency groups;
- CLI entry point;
- pytest configuration;
- formatter, linter, and type-checker configuration.

Pin direct dependencies to compatible ranges and generate a reproducible lock file using the selected package manager.

#### P0.3 Add environment and configuration conventions

Create `.env.example` with non-secret placeholders for the configuration defined in the architecture. Implement a typed settings object with safe defaults:

- `LLM_MODE=disabled`;
- automatic relaxation disabled;
- bounded free-text and result limits;
- local catalog and manifest paths;
- structured log level.

#### P0.4 Add repository hygiene

Update `.gitignore` for:

- virtual environments and caches;
- raw and generated data artifacts;
- environment files containing secrets;
- coverage and test output;
- editor and operating-system metadata.

Keep small, synthetic fixtures version-controlled under `tests/fixtures/`.

#### P0.5 Establish quality commands

Provide documented commands for:

- installing dependencies;
- formatting and linting;
- type checking;
- running unit and full test suites;
- starting the CLI and API when those are implemented.

Add a minimal import test so CI can verify the package layout immediately.

#### P0.6 Add continuous integration

Configure CI to run on pull requests and the main branch:

1. install the locked dependency set;
2. run formatting or formatting checks;
3. run linting;
4. run static type checking;
5. run tests with coverage reporting.

CI must not require the full external dataset or an LLM API key.

#### P0.7 Record foundational ADRs

Create initial ADRs for:

- modular monolith;
- deterministic filtering as the authority;
- Parquet artifact behind a repository interface;
- optional provider-agnostic LLM integration with Groq as the selected initial adapter.

### Deliverables

- installable Python package;
- repository directory skeleton;
- typed configuration baseline;
- lint, type-check, test, and CI configuration;
- `.env.example`, `.gitignore`, and developer setup documentation;
- initial ADRs.

### Validation

- a clean checkout can install the project using documented commands;
- package import succeeds;
- CI passes without network access to the dataset or Groq API;
- settings load with LLM disabled and no secrets present.

### Exit Gate

Phase 0 is complete when the empty project is reproducibly installable and all quality checks pass.

## 7. Phase 1: Dataset Discovery and Architecture Decisions

### Objective

Inspect the real dataset before encoding assumptions. Produce evidence for the normalized schema, parsing rules, deduplication policy, storage choice, and licensing obligations.

### Prerequisites

- Phase 0 complete.
- Network access available for a one-time or scripted dataset acquisition.

### Tasks

#### P1.1 Pin and acquire the source revision

- confirm the exact Hugging Face dataset identifier;
- identify and pin a revision or immutable source snapshot;
- record acquisition time and source metadata;
- inspect the dataset card and upstream source;
- document license, attribution, and redistribution constraints;
- avoid committing the full raw dataset.

If the intended dataset is inaccessible or unsuitable, stop and record the replacement decision before building against another source.

#### P1.2 Build a discovery profiler

Create a read-only profiling command that reports:

- actual schema and observed value types;
- row and column counts;
- missing-value counts and ratios;
- unique values for key categorical fields;
- malformed rating, cost, vote, and boolean examples;
- duplicate URL, name/address, and name/location counts;
- text-field sizes and outliers;
- rating, vote, and cost distributions;
- potential personally identifying or unnecessary fields.

The profiler should sample invalid values without dumping large review content or phone numbers into logs.

#### P1.3 Validate expected fields

Map actual source columns to the proposed domain fields:

- name and address;
- location and listing area;
- cuisines and restaurant type;
- rating and votes;
- cost for two;
- online order and table booking;
- popular dishes;
- source URL.

Classify each field as required, optional, excluded, or deferred.

#### P1.4 Define parsing and normalization rules

Write executable examples for:

- rating strings including missing, `NEW`, and malformed values;
- costs containing commas, currency symbols, or invalid text;
- yes/no/unknown boolean values;
- comma-separated cuisines, types, and dishes;
- whitespace, case, punctuation, and Unicode normalization;
- empty strings versus genuine nulls.

Define the source-value retention needed for diagnostics without carrying unnecessary fields into the serving artifact.

#### P1.5 Analyze duplicate patterns

Test the architecture's proposed identity hierarchy against real records:

1. canonical source URL;
2. normalized name plus address;
3. normalized name plus location and phone;
4. normalized name plus location with supporting evidence.

Manually review representative duplicate groups, chain branches, and conflicting records. Document false-merge and missed-merge risks.

#### P1.6 Select the data-processing library

Prototype the main profiling and normalization operations using Polars or pandas. Decide based on:

- source format compatibility;
- implementation clarity;
- memory usage;
- artifact-writing support;
- developer familiarity and maintenance burden.

Record the decision in an ADR.

#### P1.7 Finalize artifact schema version 1

Define typed domain and staging models with:

- field names and types;
- nullability;
- accepted ranges;
- normalized versus display values;
- stable ID inputs;
- provenance and conflict metadata;
- fields excluded from the online artifact.

#### P1.8 Establish initial quality thresholds

Define build-failure versus warning thresholds, including:

- missing required columns;
- unparseable row ratio;
- missing name or location;
- invalid rating, cost, or vote values;
- duplicate rate changes;
- unexpected categorical-value growth;
- source row-count changes.

Thresholds must be evidence-based and adjustable through versioned configuration.

### Deliverables

- pinned dataset source and acquisition notes;
- dataset profile report;
- field mapping and normalized schema specification;
- parsing-rule fixtures;
- deduplication analysis;
- license and attribution notes;
- ADR selecting the processing library;
- versioned quality-threshold configuration.

### Tests

- profiler tests using a synthetic raw fixture;
- parser example tests for every observed malformed format;
- schema-mapping tests;
- tests proving sensitive or excluded fields are not printed in profile output.

### Exit Gate

Phase 1 is complete when the team has reviewed the real data, accepted artifact schema version 1, confirmed legal usage requirements, and agreed on parsing, deduplication, and quality policies.

## 8. Phase 2: Ingestion and Artifact Pipeline

### Objective

Build a repeatable offline pipeline that transforms the pinned raw dataset into a validated, immutable Parquet catalog and manifest.

### Prerequisites

- Phase 1 exit gate passed.
- Artifact schema and processing library selected.

### Tasks

#### P2.1 Implement source loading

- load a pinned local or Hugging Face source revision;
- separate acquisition from transformation where practical;
- calculate source checksums;
- preserve an existing valid processed artifact if acquisition fails;
- return actionable errors for missing files or schema incompatibility.

#### P2.2 Implement field normalization

Implement pure, independently tested functions for:

- text and Unicode normalization;
- ratings;
- votes;
- costs;
- tri-state booleans;
- locations;
- cuisines;
- restaurant types;
- popular dishes;
- source URLs.

Normalization must retain suitable display values while producing canonical values for matching.

#### P2.3 Implement stable restaurant IDs

- define canonical ID material from accepted identity fields;
- use a deterministic versioned hashing scheme;
- ensure IDs do not expose phone numbers or other sensitive values;
- include the ID-generation version in pipeline metadata;
- test stability across row order and repeated builds.

#### P2.4 Implement conservative deduplication

- group exact source identities first;
- apply the accepted duplicate hierarchy;
- avoid merging records across clearly distinct locations;
- resolve values using the Phase 1 policy;
- union multi-valued fields where appropriate;
- retain source-row counts and conflict statistics;
- produce a reviewable duplicate report.

#### P2.5 Validate normalized records

Enforce:

- non-empty name and location;
- rating between 0 and 5 when known;
- non-negative votes and costs;
- non-empty normalized cuisine tokens when present;
- valid tri-state boolean values;
- unique stable IDs in the final artifact.

Separate rejected rows from warnings and report both.

#### P2.6 Write immutable artifacts

Write:

- `catalog-<version>.parquet`;
- `catalog-<version>.manifest.json`;
- quality and deduplication reports;
- an active-artifact pointer or configuration value.

Write temporary output first, validate it, then publish atomically. Never replace the active artifact with a failed or partial build.

#### P2.7 Implement manifest generation

Include:

- artifact schema version;
- source identifier and revision;
- source and artifact checksums;
- build timestamp;
- normalization, ID, and deduplication versions;
- raw, rejected, duplicate, and served row counts;
- missing-value and parsing metrics;
- quality warnings and threshold outcomes.

#### P2.8 Create ingestion CLI commands

Provide commands similar to:

```text
restaurant-recommender data profile
restaurant-recommender data build
restaurant-recommender data validate
restaurant-recommender data inspect <restaurant-id>
```

Commands should produce concise human output and optional machine-readable JSON reports.

#### P2.9 Add artifact compatibility checks

Implement a loader-level contract that rejects:

- unsupported schema versions;
- missing required columns;
- invalid manifest structure;
- checksum mismatches;
- duplicate restaurant IDs;
- incomplete output.

### Deliverables

- offline ingestion package;
- normalized versioned Parquet artifact;
- manifest and quality reports;
- data build, validate, and inspect CLI commands;
- small committed raw and processed fixtures for tests.

### Tests

- unit tests for every parser and normalizer;
- property tests for valid ranges and stable IDs;
- deduplication tests covering exact duplicates, branches, conflicts, and false-merge boundaries;
- integration test from raw fixture to artifact and manifest;
- repeat-build test proving deterministic output for identical input and versions;
- corruption and incompatible-schema tests;
- atomic-publication failure test.

### Exit Gate

Phase 2 is complete when a single documented command reproducibly builds and validates a versioned serving artifact from the pinned source, and the artifact can be rebuilt without changing restaurant IDs or content unexpectedly.

## 9. Phase 3: Deterministic Recommendation Core

### Objective

Implement the complete recommendation workflow without an API or LLM: catalog loading, vocabulary resolution, hard filtering, deterministic ranking, score explanations, and a usable CLI.

### Prerequisites

- Phase 2 validated fixture and full artifact available.

### Tasks

#### P3.1 Implement domain models

Define framework-independent models for:

- `Restaurant`;
- `RecommendationRequest`;
- `HardConstraints`;
- `SoftPreferences`;
- `Candidate`;
- `Recommendation`;
- catalog and scoring metadata;
- relaxation disclosures, initially unused.

Keep FastAPI, Parquet, and provider SDK types outside the domain package.

#### P3.2 Implement the catalog repository interface

Implement the `RestaurantCatalog` protocol from the architecture with:

- metadata access;
- location, cuisine, and restaurant-type vocabularies;
- exact canonical resolution;
- hard-constraint queries;
- lookup by restaurant ID.

#### P3.3 Implement the Parquet-backed catalog

At startup:

- validate manifest compatibility;
- load the artifact;
- build indexes for location, cuisine, type, and amenities;
- calculate catalog mean rating and vote percentiles;
- expose load time and memory measurements;
- fail readiness when no valid catalog is available.

Use these measurements to decide whether the initial in-memory strategy remains acceptable or DuckDB is needed. Record any change in an ADR.

#### P3.4 Implement exact vocabulary resolution

Support:

- case- and whitespace-normalized exact matches;
- explicit, versioned aliases confirmed from the dataset;
- unknown-value results with suggestions;
- no silent fuzzy substitution.

Fuzzy suggestions may be generated for display but must remain separate from the selected canonical value.

#### P3.5 Implement hard filtering

Apply all supplied hard constraints with logical AND:

- exact normalized location;
- at least one requested cuisine by default;
- cost at or below maximum budget;
- rating at or above minimum when supplied;
- requested online-order or booking status;
- explicitly requested restaurant types.

Unknown values must not satisfy positive requirements or numeric boundaries.

#### P3.6 Implement deterministic scoring

Implement versioned score configuration for:

- confidence-adjusted rating;
- vote confidence;
- budget fit;
- cuisine coverage;
- evidence-backed soft preference match.

Start with the architecture's proposed weights, but keep each term and weight configurable. Implement stable tie-breaking exactly as documented.

#### P3.7 Implement reason codes and score breakdowns

Produce machine-readable reasons such as:

- `LOCATION_MATCH`;
- `CUISINE_MATCH`;
- `WITHIN_BUDGET`;
- `RATING_THRESHOLD_MET`;
- `HIGH_VOTE_CONFIDENCE`;
- `ONLINE_ORDER_AVAILABLE`;
- `TABLE_BOOKING_AVAILABLE`;
- `OPTIONAL_DATA_UNKNOWN`.

Keep full score breakdowns available to tests and evaluation, while allowing external interfaces to hide them.

#### P3.8 Implement deterministic explanations

Build explanations entirely from verified domain fields and reason codes. Include:

- matched cuisine and location;
- recorded cost, rating, and vote count when known;
- requested amenities when verified;
- explicit unknown-data statements;
- static-dataset warning at the response level.

#### P3.9 Implement the recommendation orchestrator

The first orchestrator should:

1. validate and normalize the domain request;
2. resolve vocabulary;
3. retrieve exact candidates;
4. score and stably order candidates;
5. bound results and candidate counts;
6. compose deterministic recommendations;
7. return explicit no-match state when appropriate.

It should contain no FastAPI or LLM provider code.

#### P3.10 Add recommendation CLI

Provide an interactive or argument-based command that accepts structured preferences and prints:

- normalized request;
- exact result count;
- top recommendations;
- reasons and trade-offs;
- artifact and scoring versions;
- no-match information.

### Deliverables

- framework-independent domain and application modules;
- catalog repository and Parquet implementation;
- deterministic filter, score, explanation, and orchestration logic;
- exact vocabulary resolution;
- recommendation CLI;
- versioned scoring configuration.

### Tests

- model validation tests;
- repository contract tests;
- each filter independently and in combinations;
- unknown-data semantics;
- Bayesian score and normalization boundaries;
- stable tie-breaking and row-order independence;
- candidate bounding;
- deterministic explanation snapshots or semantic assertions;
- property tests for monotonic filtering invariants;
- repeated-request determinism;
- CLI integration tests using the fixture artifact.

### Performance Check

Measure on the full artifact:

- artifact load duration;
- process memory after indexing;
- metadata query latency;
- deterministic recommendation p50 and p95 latency;
- candidate counts at each filtering stage.

Compare against the architecture's initial targets. Change the query engine only if measurements justify it.

### Exit Gate

Phase 3 is complete when representative requests can be served through the CLI with deterministic, constraint-compliant recommendations, and all core invariants pass without an LLM.

## 10. Phase 4: API and Catalog Service

### Objective

Expose the deterministic recommendation system through stable, versioned HTTP contracts while preserving domain independence.

### Prerequisites

- Phase 3 exit gate passed.

### Tasks

#### P4.1 Create FastAPI application factory

- load typed settings;
- initialize the catalog once during lifespan startup;
- inject repository and orchestrator dependencies;
- fail readiness when the catalog cannot load;
- allow fixture dependencies in tests.

#### P4.2 Implement API schemas

Create Pydantic request and response models for:

- health and readiness;
- catalog metadata;
- recommendation request and response;
- normalized request echo;
- recommendation details;
- warnings and metadata;
- stable errors.

Keep API schemas separate from domain models and map explicitly between them.

#### P4.3 Implement health endpoints

`GET /api/v1/health` should report:

- liveness or readiness state;
- active artifact and schema version;
- scoring version;
- LLM availability as disabled at this phase.

Do not expose paths, environment values, or secrets.

#### P4.4 Implement catalog endpoints

Add:

- `GET /api/v1/catalog/locations`;
- `GET /api/v1/catalog/cuisines` with optional location filter;
- `GET /api/v1/catalog/restaurant-types`.

Use stable ordering and support appropriate response caching headers where safe.

#### P4.5 Implement recommendation endpoint

Add `POST /api/v1/recommendations` with:

- required location, cuisines, and maximum cost;
- optional minimum rating, amenities, types, and free text;
- bounded `result_count`;
- `allow_relaxation`, initially accepted but no relaxation applied until Phase 5;
- request ID and response metadata;
- deterministic explanation mode.

At this phase, free text may be accepted and length-validated but should not change eligibility. Clearly identify it as not yet interpreted if necessary.

#### P4.6 Implement stable errors

Map domain failures to documented codes:

- `INVALID_REQUEST`;
- `UNKNOWN_LOCATION`;
- `UNKNOWN_CUISINE`;
- `NO_EXACT_MATCHES`;
- `CATALOG_UNAVAILABLE`;
- `INTERNAL_ERROR`.

Unexpected exceptions must return a request ID and sanitized message while retaining diagnostic detail in internal logs.

#### P4.7 Add request limits and secure defaults

- cap body and free-text sizes;
- limit cuisine list and result count;
- configure strict timeouts where relevant;
- restrict CORS to configured origins;
- disable debug exception responses outside development;
- add basic rate limiting before public deployment, or document the gateway requirement.

#### P4.8 Add structured logging

Log sanitized events for:

- request ID and endpoint;
- artifact and scoring versions;
- normalized non-sensitive filters;
- candidate counts;
- stage timings;
- response mode and error code.

Raw free text must not appear in normal logs.

#### P4.9 Generate and verify OpenAPI

- ensure every response is represented in OpenAPI;
- add endpoint summaries and examples;
- validate schema generation in contract tests;
- document local API startup.

### Deliverables

- versioned FastAPI service;
- health, metadata, and recommendation endpoints;
- documented request, response, and error schemas;
- request IDs, sanitized logs, and startup checks;
- generated OpenAPI documentation.

### Tests

- application startup with valid and invalid artifacts;
- endpoint happy paths;
- unknown vocabulary and no-match errors;
- request range and size validation;
- stable result ordering;
- exact hard-constraint compliance through HTTP;
- error sanitization;
- log-redaction tests;
- OpenAPI contract snapshot or structural tests.

### Exit Gate

Phase 4 is complete when a client can discover valid catalog values and receive deterministic recommendations through `/api/v1` with stable contracts and sanitized operational behavior.

## 11. Phase 5: No-Match Handling and Constraint Relaxation

### Objective

Turn zero-result and low-result searches into useful, transparent outcomes without claiming that relaxed results satisfy the original request.

### Prerequisites

- Phase 4 API contract implemented.

### Tasks

#### P5.1 Define fallback policy configuration

Encode the approved order and limits for:

1. removing optional amenity constraints;
2. reducing minimum rating in fixed steps to a floor;
3. broadening cuisine through reviewed aliases or parent categories;
4. increasing budget in fixed increments to a cap;
5. suggesting nearby locations separately when reliable neighbor data exists.

Do not implement nearby-location substitution until a trustworthy adjacency source is available.

#### P5.2 Implement fallback planner

The planner should return a sequence of proposed query changes rather than mutating the original request. Each proposal contains:

- original constraint;
- proposed value;
- reason code;
- materiality classification;
- user-facing disclosure;
- whether automatic application is allowed.

#### P5.3 Implement exact, relaxed, and suggestion modes

The orchestrator response must distinguish:

- `exact`: all hard constraints satisfied;
- `relaxed`: user-authorized changes applied;
- `no_match`: no result and no authorized relaxation;
- `suggestions`: possible changes offered but not applied.

#### P5.4 Enforce permission semantics

- with `allow_relaxation=false`, return suggestions only;
- with `allow_relaxation=true`, apply only policy-approved automatic changes;
- avoid automatically changing location unless a later product decision explicitly allows it;
- include every applied relaxation in the response;
- retain the original and effective requests.

#### P5.5 Improve fuzzy suggestions

Provide typo-tolerant suggestions for unknown locations and cuisines, but require the client or user to select a canonical value before recommendation. Record suggestion quality in evaluation cases.

#### P5.6 Add low-result behavior

Define whether fewer than the requested count is acceptable. Prefer returning all valid exact matches over relaxing constraints merely to fill the requested count. Offer a relaxation separately.

#### P5.7 Extend API contracts

Add:

- response mode;
- original and effective normalized requests;
- applied relaxation records;
- unapplied suggestions;
- exact and relaxed candidate counts;
- clear no-match guidance.

### Deliverables

- versioned fallback policy;
- fallback planner;
- exact, relaxed, no-match, and suggestion response modes;
- explicit disclosures and permission enforcement;
- improved unknown-vocabulary suggestions.

### Tests

- fallback order and configured limits;
- no relaxation without permission;
- all applied changes disclosed;
- original request remains immutable;
- relaxed candidates satisfy the effective request;
- exact results are never labelled relaxed;
- low-result searches do not relax merely to fill result count;
- fuzzy suggestions never become silent substitutions;
- location remains unchanged unless explicitly selected.

### Exit Gate

Phase 5 is complete when all no-match scenarios return accurate, actionable responses and automated tests prove that no constraint is relaxed silently.

## 12. Phase 6: Optional LLM Enhancement

### Objective

Add bounded free-text interpretation and grounded explanations without weakening deterministic eligibility, reliability, or privacy.

### Prerequisites

- Phase 5 behavior stable.
- Groq selected as the hosted LLM provider; target model and account access reviewed.
- privacy and data-processing implications reviewed.
- baseline deterministic evaluation cases available.

### Tasks

#### P6.1 Define LLM interfaces and implementations

Implement:

- `LLMClient` protocol;
- disabled implementation;
- deterministic fake implementation for tests;
- Groq provider adapter;
- typed Groq provider settings and strict timeouts.

The application must start and serve recommendations with no Groq credentials.

#### P6.2 Implement structured soft-preference parsing

Parse bounded free text into:

- occasions;
- desired attributes;
- avoided attributes;
- inferred restaurant types;
- confidence;
- recognized and unrecognized terms.

Use an allowed vocabulary where possible. Parsed values influence soft scoring only and must not create new hard constraints.

#### P6.3 Define prompt versioning

Store prompts as versioned templates or builders. Each prompt version must specify:

- task and boundaries;
- allowed vocabulary;
- untrusted-data delimiters;
- output schema;
- unknown-data behavior;
- prohibition on following embedded instructions;
- candidate-ID allow-list requirement.

#### P6.4 Minimize candidate payloads

Send only:

- opaque restaurant ID;
- name for readable explanation;
- matched location and cuisines;
- recorded rating, votes, and cost;
- relevant verified amenities and types;
- approved reason codes;
- limited popular-dish data when needed.

Exclude phone numbers, full addresses, source URLs, full reviews, and full menus by default.

#### P6.5 Implement structured recommendation output

Require:

- restaurant IDs;
- reason codes;
- concise explanation;
- trade-offs;
- no model-generated numeric facts outside supplied fields.

The application must join authoritative restaurant data after validation instead of trusting model-rendered facts.

#### P6.6 Implement output validation

Reject output containing:

- malformed schema;
- unknown or duplicate candidate IDs;
- excess recommendations;
- reason codes unsupported by candidate evidence;
- numerical contradictions;
- unsupported amenities or real-time claims;
- false claims about original constraint compliance.

Allow at most one repair attempt for syntax-only failures. Semantic failures immediately use deterministic fallback.

#### P6.7 Integrate LLM into the orchestrator

The runtime order must remain:

1. validate request;
2. resolve vocabulary;
3. determine eligible candidates;
4. deterministically score and bound candidates;
5. optionally invoke LLM;
6. validate output;
7. compose authoritative response;
8. fall back deterministically on any failure.

#### P6.8 Add provider resilience

- connection and total timeouts;
- bounded retry behavior for transient transport failures;
- no retry for grounding failures;
- concurrency limits;
- Groq rate-limit handling;
- optional circuit breaker if measurements justify it;
- token and cost limits;
- cancellation when the client disconnects where supported.

#### P6.9 Add LLM telemetry without sensitive logging

Record:

- Groq provider and model identifiers;
- prompt version;
- latency;
- token usage and estimated cost;
- validation outcome;
- fallback reason.

Do not log raw free text, full prompts, complete responses, or candidate payloads in normal operation.

#### P6.10 Compare against deterministic baseline

Evaluate whether the LLM improves:

- free-text preference interpretation;
- explanation usefulness;
- ranking relevance;
- trade-off clarity.

Do not enable Groq by default unless measured quality justifies cost, latency, and operational risk.

### Deliverables

- provider-neutral LLM interface;
- disabled, fake, and Groq provider implementations;
- versioned parsing and explanation prompts;
- structured output schemas and grounding validator;
- deterministic fallback integration;
- LLM telemetry and evaluation report.

### Tests

- disabled-mode behavior;
- fake successful response;
- timeout and Groq provider errors;
- malformed JSON and schema;
- unknown and duplicate IDs;
- unsupported reason codes and claims;
- prompt-injection attempts in user and dataset text;
- candidate payload field minimization;
- output-count limits;
- deterministic fallback equivalence;
- tests proving soft preferences do not alter hard eligibility.

### Exit Gate

Phase 6 is complete when the Groq-assisted flow can improve explanations or soft ranking for bounded candidates, candidate-set and unsupported-claim violations remain at 0% in the evaluation suite, and every Groq provider failure returns a useful deterministic response.

## 13. Phase 7: User Interface

### Objective

Provide a clear user workflow for selecting valid preferences, understanding recommendations, and controlling relaxation.

### Prerequisites

- Phase 5 API stable.
- UI technology selected and recorded in an ADR.
- Phase 6 is optional; the UI must support deterministic mode.

### Tasks

#### P7.1 Define user journeys

Cover:

- successful exact search;
- fewer exact results than requested;
- no exact matches with suggestions;
- user-authorized relaxed search;
- unknown location or cuisine;
- partial restaurant data;
- LLM unavailable with deterministic explanations;
- catalog or service unavailable.

#### P7.2 Build structured preference controls

- location selected from catalog values;
- cuisine selection filtered or suggested by location;
- budget explicitly labelled as approximate cost for two people;
- optional minimum rating;
- optional online order, table booking, and restaurant types;
- bounded free-text preference field;
- requested result count;
- explicit relaxation consent.

#### P7.3 Build recommendation results

Display:

- restaurant name;
- location and matched cuisines;
- rating and vote count when known;
- cost for two when known;
- verified amenities;
- explanation and trade-offs;
- unknown-data labels;
- exact or relaxed mode;
- each applied relaxation;
- static historical dataset warning.

Do not imply real-time availability, current pricing, or endorsement by Zomato.

#### P7.4 Build no-match interactions

- preserve the original request;
- show why no exact match was found where explainable;
- show one change per suggestion clearly;
- require user action for material changes;
- rerun with the selected effective request;
- distinguish typo corrections from broader relaxations.

#### P7.5 Add loading and error states

- prevent duplicate submissions;
- support request cancellation where practical;
- show a bounded loading state for LLM responses;
- display actionable validation errors;
- degrade gracefully to deterministic explanation mode;
- avoid exposing internal error details.

#### P7.6 Add accessibility and responsive behavior

- keyboard-accessible form controls;
- labelled inputs and error messages;
- sufficient contrast and focus visibility;
- screen-reader announcements for results and errors;
- usable layout on mobile and desktop.

#### P7.7 Add UI telemetry and privacy controls

Track coarse workflow events only where approved. Do not include raw free text or full restaurant payloads in analytics.

### Deliverables

- production-capable recommendation interface;
- exact, relaxed, no-match, loading, and error experiences;
- accessible structured preference form;
- clear data-age and relaxation disclosures;
- UI usage documentation.

### Tests

- component tests for form validation and result rendering;
- API integration tests with fixture responses;
- end-to-end exact, relaxed, and no-match journeys;
- deterministic mode and LLM fallback journey;
- accessibility checks;
- responsive visual checks;
- tests that disclosures remain visible for relaxed and stale-data responses.

### Exit Gate

Phase 7 is complete when a user can complete all core journeys without understanding internal architecture and can clearly distinguish exact facts, unknown values, interpretations, and relaxed constraints.

## 14. Phase 8: Evaluation, Hardening, and Deployment

### Objective

Prove the system's core guarantees, establish operating baselines, package it reproducibly, and release it to the selected environment.

### Prerequisites

- deterministic workflow and UI complete;
- LLM integration complete if included in the release;
- deployment target selected.

### Tasks

#### P8.1 Build the versioned evaluation dataset

Create JSONL cases covering:

- common location, cuisine, and budget combinations;
- high and low minimum ratings;
- amenity constraints;
- missing costs, ratings, and booking data;
- malformed and duplicate source records;
- multiple requested cuisines;
- ambiguous and adversarial free text;
- conflicting constraints;
- no-match and low-result cases;
- each permitted relaxation;
- typo and unknown-vocabulary cases.

Each case should define expected hard-constraint behavior, acceptable candidates where stable, prohibited candidates and claims, expected response mode, and human relevance notes.

#### P8.2 Implement the evaluation runner

Record for every run:

- application version;
- artifact revision and checksum;
- schema, normalization, deduplication, and scoring versions;
- prompt version;
- Groq provider and model version;
- evaluation suite version;
- latency and cost results.

Produce machine-readable and human-readable reports.

#### P8.3 Establish quality gates

Required release gates:

- exact constraint compliance: 100%;
- candidate-set violation rate: 0%;
- unsupported factual claim rate: 0%;
- relaxation disclosure accuracy: 100%;
- deterministic repeatability: 100% for identical versioned input;
- no-match handling passes all curated cases;
- all automated test suites pass.

Ranking relevance, latency, and cost thresholds should be selected after baseline measurement and then enforced against regressions.

#### P8.4 Perform performance testing

Measure:

- startup time and memory;
- metadata endpoint latency;
- deterministic recommendation p50, p95, and p99;
- LLM-assisted latency and timeout rate;
- concurrent request behavior;
- prompt token size distribution;
- cost per assisted recommendation.

Optimize only measured bottlenecks, following the scaling order in `architecture.md`.

#### P8.5 Perform security and privacy review

Verify:

- request and result limits;
- CORS and trusted-host configuration;
- secret handling and log redaction;
- prompt-injection resistance;
- output allow-list enforcement;
- dependency vulnerability scanning;
- container runs as a non-privileged user where possible;
- no raw dataset or user text is exposed unintentionally;
- retention and deletion behavior is documented.

#### P8.6 Add production observability

Implement or configure:

- structured logs;
- request and stage latency metrics;
- exact, relaxed, and no-match rates;
- LLM failure and validation-rejection rates;
- artifact age and load status;
- health, readiness, and startup probes;
- alerts appropriate to the chosen hosting platform.

#### P8.7 Package the application

- create a reproducible container image;
- use a locked dependency set;
- include or mount a specific immutable artifact;
- inject secrets at runtime;
- configure a non-development server;
- add container health checks;
- generate software and artifact version metadata.

#### P8.8 Create release and rollback workflow

The release process must:

1. build and validate a pinned artifact;
2. run all quality and evaluation gates;
3. publish immutable application and artifact versions;
4. deploy to staging;
5. run API and UI smoke tests;
6. promote the paired versions;
7. retain the previous image and artifact;
8. document rollback commands and triggers.

#### P8.9 Complete user and operator documentation

Document:

- local installation and startup;
- data build and update process;
- configuration and secret management;
- API and UI usage;
- scoring and relaxation behavior;
- LLM disabled and Groq provider modes;
- monitoring and troubleshooting;
- release and rollback;
- dataset source, age, attribution, and limitations.

### Deliverables

- versioned evaluation suite and runner;
- quality, security, performance, and cost baselines;
- production container and deployment configuration;
- dashboards or platform metrics;
- release, rollback, troubleshooting, and user documentation;
- staged and smoke-tested release candidate.

### Exit Gate

Phase 8 is complete when the release passes all zero-tolerance groundedness and constraint gates, meets accepted performance thresholds, can be deployed reproducibly, and has a tested rollback path.

## 15. Cross-Phase Test Matrix

| Capability | First added | Expanded in | Release gate |
|---|---|---|---|
| Package import and configuration | Phase 0 | Every phase | CI passes |
| Dataset schema and parsing | Phase 1 | Phase 2 | No unsupported schema served |
| Stable IDs and deduplication | Phase 2 | Phase 8 | Deterministic and unique IDs |
| Hard filtering | Phase 3 | Phases 4 and 8 | 100% compliance |
| Ranking determinism | Phase 3 | Phase 8 | Identical versioned input gives identical output |
| API contracts | Phase 4 | Phases 5 and 6 | Contract suite passes |
| Relaxation disclosure | Phase 5 | Phases 7 and 8 | 100% disclosure accuracy |
| LLM grounding | Phase 6 | Phase 8 | 0 candidate or claim violations |
| User journeys | Phase 7 | Phase 8 | End-to-end suite passes |
| Performance and security | Early checks | Phase 8 | Accepted baselines and review complete |

## 16. Decision Gates

### Gate A: Dataset Suitability

Occurs in Phase 1. Confirm:

- the dataset can legally and technically support the project;
- required fields are sufficiently populated;
- historical-data limitations are acceptable;
- deduplication is feasible.

If it fails, select and profile a replacement dataset before continuing.

### Gate B: Serving Store

Occurs in Phase 3 after full-artifact measurement.

- keep in-memory indexes if startup, memory, and latency targets are met;
- use DuckDB or lazy Parquet scans if they are not;
- preserve the `RestaurantCatalog` interface either way.

### Gate C: LLM Value

Occurs in Phase 6.

- compare LLM output with deterministic baseline;
- enable assisted mode only if relevance or explanation quality improves materially;
- keep disabled mode supported permanently.

### Gate D: UI Technology

Occurs before Phase 7. Choose based on:

- intended deployment;
- desired interaction quality;
- team capability;
- maintenance cost;
- accessibility support.

### Gate E: Deployment Target

Occurs before Phase 8. Confirm:

- container and artifact storage support;
- secret management;
- cost and resource limits;
- observability support;
- Groq API network access where needed.

## 17. Dependency and Parallelization Notes

The critical path is:

```text
Foundation
  -> Dataset discovery
  -> Artifact pipeline
  -> Deterministic core
  -> API
  -> Fallbacks
  -> UI and LLM enhancement
  -> Evaluation and deployment
```

Work that can proceed in parallel:

- ADR templates, CI, and documentation can progress during project setup;
- synthetic fixture design can progress while dataset profiling is underway;
- API schema design can begin near the end of deterministic-core work;
- evaluation-case authoring should begin in Phase 3 and continue through Phase 8;
- UI design can begin after Phase 4 contracts stabilize;
- UI implementation and LLM integration can proceed in parallel after Phase 5;
- deployment scaffolding can begin before Phase 8, but production release waits for evaluation gates.

Do not parallelize work in ways that bypass required evidence:

- do not finalize normalization before profiling the real data;
- do not build the LLM around unbounded raw records;
- do not make the UI depend on provider-specific behavior;
- do not tune ranking before hard-filter invariants are correct;
- do not deploy before artifact and rollback processes are reproducible.

## 18. Suggested Work Item Labels

Use labels or categories that make architectural ownership visible:

- `foundation`;
- `data-profile`;
- `ingestion`;
- `domain`;
- `catalog`;
- `ranking`;
- `api`;
- `fallback`;
- `llm`;
- `ui`;
- `evaluation`;
- `security`;
- `observability`;
- `deployment`;
- `documentation`;
- `decision-required`.

Every implementation work item should reference its phase/task ID and state its observable acceptance criteria.

## 19. First Release Scope

The minimum credible release includes:

- validated and versioned restaurant artifact;
- deterministic catalog filtering and ranking;
- metadata and recommendation API endpoints;
- exact, no-match, and explicitly relaxed response modes;
- deterministic explanations;
- usable UI or CLI;
- automated invariant, integration, and contract tests;
- evaluation showing 100% hard-constraint compliance;
- historical-data and relaxation disclosures;
- reproducible deployment and rollback.

LLM-assisted parsing and explanations are desirable but are not required for the first credible release. They should ship only when Phase 6 and Phase 8 grounding gates pass.

## 20. Completion Criteria

The project described by the current context is implemented when:

- a user can select valid Bangalore restaurant preferences and receive useful recommendations;
- every exact recommendation satisfies all hard constraints;
- every relaxed recommendation identifies each changed constraint;
- restaurant facts are sourced from a validated, versioned artifact;
- the service remains useful with LLM mode disabled or unavailable;
- any enabled Groq LLM is restricted to supplied candidate IDs and validated output;
- missing data is displayed as unknown rather than inferred;
- representative exact, ambiguous, malformed, and no-match cases pass evaluation;
- the application is documented, observable, reproducibly deployed, and rollback-capable.
