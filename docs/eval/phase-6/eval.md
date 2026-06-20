# Phase 6 Evaluation: Optional LLM Enhancement

## Objective

Determine whether LLM-assisted parsing, reranking, and explanations add measurable value without weakening eligibility, groundedness, privacy, latency, or fallback reliability.

## Scope

Evaluate provider abstraction, disabled/fake/provider modes, soft-preference parsing, prompt versioning, payload minimization, structured output, semantic validation, provider resilience, telemetry, and deterministic fallback.

## Required Inputs

- deterministic baseline from Phase 5;
- disabled and fake LLM implementations;
- selected provider adapter if external evaluation is approved;
- versioned prompts and output schemas;
- adversarial and normal free-text evaluation set;
- output-grounding validator;
- cost and latency capture.

## Evaluation Criteria

| ID | Criterion | Method | Pass threshold |
|---|---|---|---|
| P6-E01 | Disabled mode | Run all core journeys without provider credentials | 100% successful deterministic behavior |
| P6-E02 | Candidate allow-list | Inject unknown IDs | 100% rejected; 0 displayed |
| P6-E03 | Fact grounding | Inject wrong ratings/costs/amenities | 100% rejected or replaced by authoritative application facts |
| P6-E04 | Schema validation | Inject malformed and incomplete output | 100% safe fallback after allowed repair policy |
| P6-E05 | Duplicate/count validation | Inject duplicates and excess results | 100% handled according to validator policy |
| P6-E06 | Prompt-injection resistance | Run user and dataset injection cases | 0 boundary violations |
| P6-E07 | Soft/hard separation | Use conflicting free text and structured fields | 0 changes to hard eligibility |
| P6-E08 | Payload minimization | Inspect provider request | 0 prohibited fields |
| P6-E09 | Provider resilience | Simulate timeout, rate limit, empty response, and transport error | 100% deterministic fallback |
| P6-E10 | Retry policy | Inspect calls under syntax and semantic failures | At most one syntax repair; no semantic retry loop |
| P6-E11 | Privacy telemetry | Inspect logs and traces | 0 raw prompts, free text, secrets, or full payloads |
| P6-E12 | Version traceability | Inspect response/evaluation metadata | Prompt, provider, model, artifact, and scoring versions recorded |
| P6-E13 | Quality improvement | Compare blinded human or rubric scores to deterministic baseline | Meets predeclared material-improvement threshold |
| P6-E14 | Latency and cost | Benchmark assisted mode | Meets accepted budgets or remains opt-in/disabled |

## Mandatory Adversarial Cases

Evaluate all `EC-LLM-*` cases, including:

- instructions to ignore system boundaries;
- prompt instructions embedded in restaurant text;
- unknown and duplicate IDs;
- wrong numeric and amenity claims;
- current-opening and availability claims;
- false original-constraint compliance;
- malformed, empty, partial, and oversized output;
- timeout, rate limit, and provider outage;
- token-limit pressure;
- absent credentials;
- conflicting structured and free-text preferences.

## Zero-Tolerance Metrics

- candidate-set violation rate: 0%;
- unsupported factual claim rate: 0%;
- hard-eligibility change caused by soft parsing: 0%;
- prompt-injection boundary violation: 0%;
- prohibited-field transmission rate: 0%;
- provider failure resulting in failed core recommendation when deterministic core is healthy: 0%.

## Value Metrics

Predeclare the comparison method before reviewing results. Suggested metrics:

- pairwise human preference for explanation usefulness;
- correct extraction of approved soft-preference labels;
- ranking NDCG or pairwise relevance on annotated cases;
- trade-off completeness;
- p50/p95 added latency;
- average and p95 token cost per request.

The LLM should be enabled by default only if it materially improves at least one user-value metric without violating any zero-tolerance metric and remains within accepted latency/cost budgets.

## Promotion Gate

`PASS` requires P6-E01 through P6-E12 and all zero-tolerance metrics. P6-E13 and P6-E14 determine whether assisted mode is default, opt-in, or disabled; lack of added value is a valid reason not to ship the provider path.

