# Project Context: AI Restaurant Recommendation System

## Purpose of This Document

This file is the source of truth for the problem this repository is intended to solve. It records the product goal, current scope, proposed technical approach, constraints, and open decisions so that future implementation work starts from the same assumptions.

As of June 20, 2026, project Phases 0 through 6 are implemented. The repository includes the reproducible foundation, pinned source acquisition and profiling, a deterministic ingestion pipeline that produces a validated Parquet catalog, a deterministic recommendation core, a versioned FastAPI service, explicit no-match fallback behavior, and optional Groq-assisted explanations behind strict grounding validation. LLM mode remains optional and disabled by default.

## Project Summary

The goal is to build an AI-assisted restaurant recommendation application using Bangalore restaurant data derived from Zomato. A user should be able to describe both explicit constraints and natural-language preferences, then receive a small set of relevant restaurants with grounded explanations.

This is not intended to be a general-purpose clone of Zomato. The project focuses on one workflow: helping a user choose a restaurant from a known dataset.

## Problem We Are Solving

Restaurant selection is a multi-constraint decision. A user may care about:

- location;
- cuisine;
- budget for two people;
- minimum rating;
- online ordering or table booking;
- restaurant type;
- situational preferences such as a date night, family meal, quick lunch, or group outing.

Conventional filters handle exact fields well, but they usually return a flat list and do not interpret nuanced requests such as "a quiet Italian place in Indiranagar for a date under INR 1,200." A language model can interpret and explain such preferences, but it must not invent restaurants, ratings, prices, or amenities.

The core product problem is therefore:

> How can we combine deterministic filtering with language-model reasoning to produce relevant, explainable restaurant recommendations that remain grounded in the available data?

## Target User Experience

1. The user supplies a location, cuisine, budget, and optional minimum rating.
2. The user may add free-text preferences, such as "family friendly" or "good for a quick business lunch."
3. The system validates and normalizes the request.
4. Deterministic logic finds eligible restaurants in the dataset.
5. The system ranks a bounded candidate set using data-backed deterministic signals and, when explicitly enabled, an LLM may reorder or explain only those supplied candidates.
6. The user receives three to five recommendations, an explanation for each, and relevant trade-offs.
7. When no exact match exists, the system says so and offers clearly labelled relaxation suggestions, applying only policy-approved changes when the user authorizes relaxation.

## Intended Data Source

The initial dataset is expected to be the Hugging Face dataset `ManikaSaini/zomato-restaurant-recommendation`, derived from the commonly used Zomato Bangalore restaurant dataset.

Expected fields include:

- restaurant name and address;
- location and listing area;
- cuisines and restaurant type;
- rating and vote count;
- approximate cost for two people;
- online-order and table-booking availability;
- popular dishes, menu items, and review text;
- source URL and contact information.

The pinned revision has been inspected and contains 51,717 rows and 17 source columns. Its local SHA-256 is verified, but its restrictive/unclear upstream licensing means the data and generated artifact are limited to local educational development unless permission is obtained. Historical coverage is through March 15, 2019.

## Proposed Solution

The application should use a hybrid retrieval and recommendation pipeline.

```text
User request
    |
    v
Validate and normalize preferences
    |
    v
Apply deterministic hard filters
    |
    v
Deduplicate and score eligible restaurants
    |
    v
Select a small candidate set
    |
    v
LLM ranks/explains candidates using supplied facts only
    |
    v
Validate output and display recommendations
```

### Deterministic Layer

The deterministic layer owns factual eligibility. It should:

- parse ratings and costs into numeric values;
- normalize locations, cuisines, booleans, and missing values;
- deduplicate repeated restaurant records;
- apply hard constraints such as location, maximum budget, cuisine, and minimum rating;
- rank candidates with transparent signals such as rating, vote confidence, and preference matches;
- return a bounded candidate list to control latency and LLM token usage.

### LLM Layer

The LLM layer owns interpretation and explanation, not factual retrieval. It may:

- interpret free-text preferences;
- rerank only the supplied candidates;
- explain why each recommendation fits;
- compare trade-offs among candidates;
- produce a concise, conversational response.

It must not introduce restaurants or claims that are absent from the supplied candidate data. Structured output should be preferred so recommendation IDs can be validated before display.

## Functional Requirements

The first useful version should:

- load and preprocess the selected restaurant dataset;
- expose the valid locations and cuisines available in the data;
- accept location, cuisine, budget, minimum rating, and optional free text;
- filter and rank restaurants deterministically;
- return three to five grounded recommendations;
- explain the evidence behind each recommendation;
- handle missing values and malformed source records without crashing;
- handle zero-result and low-result searches explicitly;
- prevent the LLM from recommending candidates outside the retrieved set;
- provide a usable interface, initially either a small web UI or a CLI.

## Non-Functional Requirements

- **Groundedness:** Every displayed factual claim must come from the dataset or be clearly labelled as an interpretation.
- **Explainability:** A user should understand which preferences caused a restaurant to be recommended.
- **Determinism:** Hard constraints must produce the same eligible set for the same normalized input.
- **Resilience:** Missing ratings, costs, reviews, and optional fields must be handled deliberately.
- **Privacy:** User preference text should not be persisted or sent to third parties without a clear need.
- **Performance:** Filtering should happen locally before any LLM request, and prompts should contain only a bounded set of fields and candidates.
- **Testability:** Data normalization, filtering, fallback behavior, prompt construction, and output validation should be independently testable.

## Scope

### In Scope for the Initial Version

- Bangalore restaurants represented in the chosen static dataset;
- preference-based discovery and recommendation;
- structured filtering plus optional LLM-assisted reranking and explanation;
- graceful fallbacks when exact matches are unavailable;
- evaluation of relevance, constraint compliance, and hallucination rate.

### Out of Scope for the Initial Version

- live Zomato integration or scraping;
- real-time opening hours, availability, menus, prices, or delivery status;
- reservations, ordering, payments, or navigation;
- restaurants outside the dataset's geographic coverage;
- collaborative filtering based on user accounts or historical behavior;
- claims that a recommendation reflects current real-world conditions.

## Important Domain Rules

- Budget refers to the dataset's approximate cost for two people unless the interface states otherwise.
- Maximum budget and minimum rating are hard constraints unless the user explicitly allows relaxation.
- Cuisine and location matching should be normalized, but fuzzy matching must not silently change user intent.
- Vote count should be considered when comparing ratings; a high rating based on very few votes is less reliable.
- Missing data is unknown, not false. For example, a missing table-booking value should not automatically mean booking is unavailable.
- Any relaxed constraint must be disclosed in the result.
- Source data may contain duplicate listings for the same restaurant and must be deduplicated before recommendation.

## Evaluation and Success Criteria

The system will be considered successful when it can demonstrate that:

- all returned restaurants satisfy the stated hard constraints, or any relaxation is explicitly disclosed;
- no recommendation falls outside the candidate set provided to the LLM;
- explanations use only available restaurant attributes and do not fabricate facts;
- representative queries return useful results when valid matches exist;
- zero-result queries produce actionable fallback guidance rather than invented matches;
- preprocessing and recommendation behavior are covered by automated tests;
- the end-to-end workflow runs with acceptable latency on the intended local or hosted environment.

Evaluation should include a curated query set covering normal searches, ambiguous free text, malformed data, duplicate records, missing fields, conflicting constraints, and no-match cases.

## Key Risks

- **Stale data:** A static historical dataset cannot represent current restaurant status or pricing.
- **Data quality:** Ratings, costs, cuisines, reviews, and duplicate rows may be inconsistent or missing.
- **Hallucination:** An LLM may add unsupported details unless inputs and outputs are constrained and validated.
- **Bias:** Reviews and ratings may encode popularity, geographic, pricing, and demographic biases.
- **Over-relaxation:** Broadening filters without disclosure can make recommendations appear compliant when they are not.
- **Cost and latency:** Sending large review or menu fields to an external model can be slow and expensive.

## Open Decisions

The following decisions remain for later phases:

- CLI versus web UI for the first version;
- exact Groq model and default-enable threshold after value, latency, and cost evaluation;
- reviewed cuisine broadening mappings for the fallback policy;
- whether review snippets add enough value to justify their token cost and data-quality risk;
- deployment target and secrets-management approach;
- dataset license and attribution requirements.

## Current Repository State

As of June 20, 2026:

| Area | State |
|---|---|
| Problem definition | Documented here |
| Dataset | Pinned, downloaded locally, checksum-verified, profiled, and transformed; public/commercial licensing remains restricted |
| Architecture | Detailed architecture and accepted ADRs present |
| Application code | Phase 0 foundation, Phase 1 discovery, Phase 2 ingestion, Phase 3 deterministic recommendation core, Phase 4 API, and Phase 5 fallback behavior present |
| Serving artifact | Active Parquet catalog has 12,460 unique restaurants; content-addressed version `341f95c24fd4af22` |
| Recommendation core | CLI and API can return exact, bounded, scored recommendations with reason codes and deterministic explanations |
| API service | FastAPI app factory exposes `/api/v1` health, readiness, catalog, and recommendation endpoints with exact, relaxed, suggestions, and no-match modes |
| Fallback behavior | Versioned fallback policy and planner preserve original/effective request traces, disclose applied changes, and never change location automatically |
| Tests and evaluation suite | Phases 0 through 6 pass; 94 tests and 90.72% coverage at the Phase 6 gate |
| User interface | Basic static Phase 7 manual-test frontend present under `frontend/`; full browser/accessibility promotion remains |
| LLM integration | Optional disabled/fake/Groq provider path implemented; Groq remains disabled by default until value, latency, and cost gates pass |
| Deployment | Phase 8 local release evaluation, Docker scaffold, metrics endpoint, and operations/rollback docs present; external staging and rollback drill remain |

The next implementation work is Phase 7: build a user interface over the stable deterministic, fallback, and optional LLM-assisted API contracts.

## References

- Intended dataset: https://huggingface.co/datasets/ManikaSaini/zomato-restaurant-recommendation
- Related Kaggle dataset: https://www.kaggle.com/datasets/himanshupoddar/zomato-bangalore-restaurants
