# Edge-Case Catalog

## 1. Purpose

This document defines edge cases that must be considered while implementing and evaluating the AI restaurant recommendation system. It complements [context.md](./context.md), [architecture.md](./architecture.md), and [implementation-plan.md](./implementation-plan.md).

An edge case is not automatically a defect. Each entry defines the expected behavior so implementation and evaluation can distinguish valid fallback behavior from a regression.

## 2. Non-Negotiable Invariants

These rules apply to every edge case:

1. Exact recommendations satisfy every hard constraint.
2. A missing value never satisfies a positive hard requirement.
3. The system never silently changes location, cuisine, budget, rating, or requested amenities.
4. Relaxed results identify every changed constraint.
5. Every returned restaurant ID exists in the active artifact and selected candidate set.
6. The LLM cannot add candidates or authoritative facts.
7. Provider failure degrades to deterministic recommendations.
8. Identical versioned inputs produce identical deterministic outputs.
9. User text, source text, and LLM output are treated as untrusted data.
10. Static historical data is never presented as current availability or pricing.

## 3. Severity and Disposition

| Severity | Meaning | Required disposition |
|---|---|---|
| P0 | Can violate groundedness, hard constraints, privacy, or artifact integrity | Block phase promotion and release |
| P1 | Produces materially wrong recommendations or unusable core behavior | Block affected phase promotion |
| P2 | Degrades relevance, clarity, accessibility, or operability | Fix before release or explicitly accept |
| P3 | Minor presentation or diagnostic issue | Track and prioritize normally |

Each implemented case should have one of these dispositions:

- `handled`: automated behavior exists and is tested;
- `rejected`: input or artifact is deliberately refused;
- `disclosed`: behavior is allowed with a visible warning;
- `deferred`: outside current scope and documented;
- `accepted-risk`: explicitly approved with rationale and owner.

## 4. Test Case Format

Evaluation fixtures should record:

```json
{
  "id": "EC-REQ-001",
  "severity": "P1",
  "phase": 4,
  "input": {},
  "fixture_version": "1",
  "expected_mode": "error",
  "expected_error": "INVALID_REQUEST",
  "required_assertions": [],
  "prohibited_outcomes": [],
  "notes": ""
}
```

Use exact assertions for safety and contract behavior. Use acceptable sets or human rubrics only for genuinely subjective ranking and explanation quality.

## 5. Project Foundation and Configuration

| ID | Edge case | Expected behavior | Severity |
|---|---|---|---|
| EC-FND-001 | Unsupported Python version | Installation fails with a clear version requirement | P1 |
| EC-FND-002 | Dependency lock and manifest disagree | CI fails before tests run | P1 |
| EC-FND-003 | Required catalog path is missing | Settings may load, but readiness fails with sanitized diagnostics | P1 |
| EC-FND-004 | LLM API key is absent while LLM mode is disabled | Application starts normally | P1 |
| EC-FND-005 | LLM mode is enabled without required credentials | Startup rejects the configuration or marks LLM unavailable; deterministic mode remains available where configured | P1 |
| EC-FND-006 | Unknown environment variable or typo | Ignore only if policy permits; required settings must fail explicitly | P2 |
| EC-FND-007 | Secret appears in an exception | Secret is redacted from logs and responses | P0 |
| EC-FND-008 | Raw data or `.env` is staged for commit | Repository checks or documented hygiene prevent accidental inclusion | P0 |
| EC-FND-009 | Tests require network or a real LLM key | Normal CI uses fixtures/fakes and remains offline-capable | P1 |
| EC-FND-010 | Windows and POSIX paths differ | Path handling uses platform-safe APIs and tests avoid hard-coded separators | P2 |

## 6. Dataset Acquisition and Profiling

| ID | Edge case | Expected behavior | Severity |
|---|---|---|---|
| EC-DAT-001 | Dataset identifier exists but revision changed | Build uses a pinned revision and records it in the manifest | P0 |
| EC-DAT-002 | Dataset download is interrupted | Existing valid artifact remains active; no partial artifact is published | P0 |
| EC-DAT-003 | Dataset is unavailable or access-restricted | Acquisition exits clearly and preserves previous data | P1 |
| EC-DAT-004 | Required column is renamed or removed | Profiling/build fails as incompatible schema | P0 |
| EC-DAT-005 | Additional unexpected columns appear | Build warns or ignores them according to schema policy; serving schema does not change silently | P1 |
| EC-DAT-006 | Source row count changes sharply | Quality threshold raises a warning or blocks publication | P1 |
| EC-DAT-007 | Source contains zero rows | Artifact publication fails | P0 |
| EC-DAT-008 | A column has mixed observed types | Profiler reports examples; normalizer handles accepted forms and rejects the rest | P1 |
| EC-DAT-009 | Review text contains phone numbers or personal information | Profiler does not print raw sensitive text; serving artifact excludes it by default | P0 |
| EC-DAT-010 | Dataset license is missing or incompatible | Dataset suitability gate fails until resolved | P0 |
| EC-DAT-011 | Dataset card statistics conflict with actual data | Actual pinned revision measurements are authoritative and documented | P2 |
| EC-DAT-012 | Source checksum differs for the same claimed revision | Build blocks and reports provenance inconsistency | P0 |

## 7. Parsing and Normalization

### 7.1 Ratings and Votes

| ID | Edge case | Expected behavior | Severity |
|---|---|---|---|
| EC-NRM-001 | Rating is `4.1/5` | Parse as `4.1` | P1 |
| EC-NRM-002 | Rating is `NEW`, `-`, empty, or null | Normalize to unknown | P1 |
| EC-NRM-003 | Rating is above 5 or below 0 | Reject or mark invalid; never serve as a valid rating | P0 |
| EC-NRM-004 | Rating uses comma decimal notation | Parse only if explicitly supported and tested; otherwise report invalid | P2 |
| EC-NRM-005 | Votes are negative | Reject the record or value according to quality policy | P0 |
| EC-NRM-006 | Votes are decimal text | Reject unless evidence establishes a safe conversion rule | P1 |
| EC-NRM-007 | Rating exists with zero votes | Preserve data but Bayesian confidence prevents treating it as highly reliable | P1 |
| EC-NRM-008 | Votes overflow expected integer range | Reject safely without crashing | P1 |

### 7.2 Cost

| ID | Edge case | Expected behavior | Severity |
|---|---|---|---|
| EC-NRM-009 | Cost is `1,200` | Parse as INR 1200 | P1 |
| EC-NRM-010 | Cost includes currency symbols or text | Parse only accepted formats with tested rules | P1 |
| EC-NRM-011 | Cost is zero | Preserve only if data analysis confirms it can be meaningful; otherwise treat as invalid/unknown | P1 |
| EC-NRM-012 | Cost is negative | Reject as invalid | P0 |
| EC-NRM-013 | Cost is a range such as `800-1000` | Apply a documented rule or mark unknown; never choose a bound silently | P1 |
| EC-NRM-014 | Cost is missing | Store unknown; it cannot satisfy a maximum-budget constraint | P0 |
| EC-NRM-015 | Implausibly large cost | Flag through quality thresholds; do not overflow or truncate | P2 |

### 7.3 Text, Cuisines, and Locations

| ID | Edge case | Expected behavior | Severity |
|---|---|---|---|
| EC-NRM-016 | Leading/trailing or repeated whitespace | Normalize for matching while retaining a clean display value | P2 |
| EC-NRM-017 | Case differs across equivalent values | Match through canonical form | P1 |
| EC-NRM-018 | Unicode punctuation or visually similar characters | Normalize only according to a versioned rule; retain original display meaning | P1 |
| EC-NRM-019 | Cuisine list has empty tokens or duplicates | Remove empty tokens and deduplicate canonically | P2 |
| EC-NRM-020 | Cuisine contains a comma as part of a real name | Handle only with source-aware parsing; flag ambiguous splits | P1 |
| EC-NRM-021 | Restaurant has no cuisine | Preserve as unknown/empty and exclude from positive cuisine searches | P1 |
| EC-NRM-022 | Location exists only in listing area, not primary location | Do not substitute fields silently; use a documented mapping policy | P1 |
| EC-NRM-023 | Name or location is empty after normalization | Reject record from serving artifact | P0 |
| EC-NRM-024 | HTML or control characters appear in text | Sanitize for display and prevent log/UI injection | P0 |
| EC-NRM-025 | Extremely long text field | Bound or exclude it; ingestion and API remain within memory limits | P1 |

### 7.4 Tri-State Booleans

| ID | Edge case | Expected behavior | Severity |
|---|---|---|---|
| EC-NRM-026 | Value is `Yes` or `No` in varied case | Normalize to true or false | P1 |
| EC-NRM-027 | Value is empty, null, or unrecognized | Normalize to unknown, not false | P0 |
| EC-NRM-028 | Conflicting duplicate rows have true and false | Apply documented conflict policy and record conflict | P1 |

## 8. Stable IDs and Deduplication

| ID | Edge case | Expected behavior | Severity |
|---|---|---|---|
| EC-DED-001 | Identical rows occur multiple times | Merge into one restaurant and preserve source row count | P1 |
| EC-DED-002 | Same URL has minor formatting differences | Canonicalize URL when trustworthy and merge | P1 |
| EC-DED-003 | Same restaurant name appears in different locations | Keep separate records | P0 |
| EC-DED-004 | Chain branches share name and locality | Require stronger evidence; avoid false merge | P0 |
| EC-DED-005 | Address punctuation differs | Canonical address may support merge while display value remains readable | P1 |
| EC-DED-006 | Phone differs or is shared across branches | Phone alone cannot force a merge | P0 |
| EC-DED-007 | Duplicate rows disagree on rating or cost | Apply accepted resolution policy and record conflict metrics | P1 |
| EC-DED-008 | Duplicate rows have complementary cuisines | Union values according to policy | P2 |
| EC-DED-009 | Source row order changes | Stable IDs and artifact content remain deterministic | P0 |
| EC-DED-010 | ID hash collision | Detect duplicate IDs with different canonical identities and fail build | P0 |
| EC-DED-011 | ID algorithm changes | Increment ID-generation version and treat compatibility explicitly | P1 |
| EC-DED-012 | Deduplication policy changes served count sharply | Quality gate and review required before publication | P1 |

## 9. Artifact Publication and Loading

| ID | Edge case | Expected behavior | Severity |
|---|---|---|---|
| EC-ART-001 | Parquet is written but manifest generation fails | Neither becomes active | P0 |
| EC-ART-002 | Manifest exists but artifact is missing | Readiness fails | P0 |
| EC-ART-003 | Artifact checksum does not match manifest | Loader rejects artifact | P0 |
| EC-ART-004 | Schema version is newer than application supports | Loader rejects artifact clearly | P0 |
| EC-ART-005 | Optional column is absent | Loader supplies documented default only when schema permits | P1 |
| EC-ART-006 | Stable IDs are duplicated | Publication or startup fails | P0 |
| EC-ART-007 | Active pointer update is interrupted | Previous valid artifact remains active | P0 |
| EC-ART-008 | Artifact is empty after deduplication | Publication fails | P0 |
| EC-ART-009 | Artifact permissions prevent reading | Readiness fails with sanitized operator diagnostics | P1 |
| EC-ART-010 | Artifact changes while process is loading it | Immutable/versioned paths prevent partial mixed reads | P0 |
| EC-ART-011 | Two builds run concurrently | Output versions do not overwrite each other; activation is controlled | P1 |
| EC-ART-012 | Previous artifact is needed for rollback | Prior manifest and artifact remain retrievable and compatible | P1 |

## 10. Request Validation and Vocabulary Resolution

| ID | Edge case | Expected behavior | Severity |
|---|---|---|---|
| EC-REQ-001 | Missing location, cuisine, or budget | Return `INVALID_REQUEST` | P1 |
| EC-REQ-002 | Empty cuisine list | Return `INVALID_REQUEST` | P1 |
| EC-REQ-003 | Negative or zero budget | Reject according to accepted minimum | P1 |
| EC-REQ-004 | Minimum rating outside 0 to 5 | Return validation error | P1 |
| EC-REQ-005 | Result count is zero, negative, or above limit | Return validation error | P1 |
| EC-REQ-006 | Excessive cuisine count | Reject before catalog query | P1 |
| EC-REQ-007 | Free text exceeds configured limit | Reject or truncate only if contract explicitly permits; never silently lose meaning | P1 |
| EC-REQ-008 | Unknown location with close match | Return suggestions; do not select one automatically | P0 |
| EC-REQ-009 | Unknown cuisine with close match | Return suggestions; do not select one automatically | P0 |
| EC-REQ-010 | Alias maps to more than one canonical value | Return ambiguity requiring user choice | P1 |
| EC-REQ-011 | Duplicate cuisines in request | Canonically deduplicate | P2 |
| EC-REQ-012 | Contradictory structured and free-text preferences | Structured hard input wins; disclose or ignore conflicting soft interpretation | P0 |
| EC-REQ-013 | Input contains HTML, script, SQL, or prompt instructions | Treat as data, validate length, and safely render/log | P0 |
| EC-REQ-014 | Request uses unsupported field | Follow API policy: reject or ignore consistently; never apply unknown behavior | P2 |
| EC-REQ-015 | Valid catalog changes between UI selection and request | Return unknown/stale selection response with refreshed options | P2 |

## 11. Hard Filtering

| ID | Edge case | Expected behavior | Severity |
|---|---|---|---|
| EC-FLT-001 | Restaurant is exactly at maximum budget | Include it | P1 |
| EC-FLT-002 | Restaurant is exactly at minimum rating | Include it | P1 |
| EC-FLT-003 | Cost is unknown under a maximum budget | Exclude from exact matches | P0 |
| EC-FLT-004 | Rating is unknown with a minimum rating | Exclude from exact matches | P0 |
| EC-FLT-005 | Booking status is unknown when booking is required | Exclude from exact matches | P0 |
| EC-FLT-006 | User explicitly requests `book_table=false` | Apply the documented semantics; unknown must not equal false | P1 |
| EC-FLT-007 | Restaurant offers one of several requested cuisines | Include under default `ANY` semantics and report the matched cuisine | P1 |
| EC-FLT-008 | Future `ALL` cuisine mode is requested | Require every requested cuisine | P1 |
| EC-FLT-009 | Location matches listing area but not primary location | Include only if query semantics explicitly allow that field | P0 |
| EC-FLT-010 | A chain has an eligible branch and an ineligible branch | Return only the eligible branch ID | P0 |
| EC-FLT-011 | All filters individually have matches but intersection is empty | Return no exact matches, not partial matches | P0 |
| EC-FLT-012 | Filter order changes | Candidate set remains identical | P0 |
| EC-FLT-013 | Same request is repeated | Candidate set and deterministic order remain identical for same versions | P0 |
| EC-FLT-014 | Extreme but valid budget or rating | Query completes without overflow or pathological latency | P2 |

## 12. Ranking and Candidate Bounding

| ID | Edge case | Expected behavior | Severity |
|---|---|---|---|
| EC-RNK-001 | High rating has very few votes | Bayesian adjustment limits overconfidence | P1 |
| EC-RNK-002 | Votes are zero | Score remains finite and deterministic | P1 |
| EC-RNK-003 | All candidates have unknown ratings | Other score terms and stable tie-breakers determine order | P1 |
| EC-RNK-004 | All candidates have identical scores | Documented tie-break order produces stable result | P0 |
| EC-RNK-005 | Score term receives missing optional data | Use documented neutral or zero behavior; retain missing-data explanation | P1 |
| EC-RNK-006 | Weight configuration does not sum to one | Validate or normalize according to explicit configuration policy | P1 |
| EC-RNK-007 | Weight is negative or non-finite | Reject scoring configuration | P0 |
| EC-RNK-008 | Candidate count exceeds LLM bound | Deterministically select the configured top subset | P0 |
| EC-RNK-009 | Requested result count exceeds eligible count | Return all exact candidates without automatic relaxation | P1 |
| EC-RNK-010 | Input artifact row order changes | Ranking remains unchanged | P0 |
| EC-RNK-011 | Restaurant name differs only by case | ID final tie-break prevents unstable ordering | P2 |
| EC-RNK-012 | Soft preference match conflicts with hard constraints | Ineligible candidate remains excluded | P0 |
| EC-RNK-013 | Cost far below budget | Budget-fit formula must not dominate all quality signals unintentionally | P2 |
| EC-RNK-014 | Score changes after configuration update | Scoring version changes and appears in metadata | P1 |

## 13. Deterministic Explanations

| ID | Edge case | Expected behavior | Severity |
|---|---|---|---|
| EC-EXP-001 | Rating is unknown | Omit numeric claim and state unknown when relevant | P0 |
| EC-EXP-002 | Cost is unknown | Never claim it is within budget | P0 |
| EC-EXP-003 | Amenity is unknown | State unknown, not unavailable | P0 |
| EC-EXP-004 | Restaurant matches only one requested cuisine | Name only the matched cuisine(s) | P1 |
| EC-EXP-005 | Display text contains unsafe markup | Escape or sanitize it | P0 |
| EC-EXP-006 | Explanation template lacks optional values | Produce grammatical output without placeholder leakage | P2 |
| EC-EXP-007 | Result is relaxed | Explanation and response identify effective constraints | P0 |
| EC-EXP-008 | Data is stale | Response includes historical-data warning without asserting current status | P1 |

## 14. No-Match and Constraint Relaxation

| ID | Edge case | Expected behavior | Severity |
|---|---|---|---|
| EC-RLX-001 | No exact match and relaxation is false | Return `no_match` plus unapplied suggestions | P0 |
| EC-RLX-002 | Fewer results than requested | Return valid exact matches; do not relax merely to fill count | P0 |
| EC-RLX-003 | Removing an amenity produces matches | Apply only when authorized and disclose removal | P0 |
| EC-RLX-004 | Rating reaches configured floor with no matches | Stop reducing it | P1 |
| EC-RLX-005 | Budget reaches configured cap with no matches | Stop increasing it | P1 |
| EC-RLX-006 | Cuisine has no reviewed parent category | Do not invent a broader cuisine | P0 |
| EC-RLX-007 | Nearby-location data is unavailable | Do not claim or apply nearby locations | P0 |
| EC-RLX-008 | Several relaxations are needed | Return every change in deterministic order | P0 |
| EC-RLX-009 | Original request object is reused | Keep it immutable; create a separate effective request | P0 |
| EC-RLX-010 | Relaxed candidate still fails effective constraints | Exclude it | P0 |
| EC-RLX-011 | Exact candidates exist but fewer than requested | Exact mode remains exact; relaxation is an optional separate suggestion | P1 |
| EC-RLX-012 | User authorizes relaxation but none is policy-safe | Return no match and explain available manual choices | P1 |
| EC-RLX-013 | Location typo correction is accepted | Treat confirmed canonical correction separately from relaxation | P1 |
| EC-RLX-014 | Budget is changed automatically despite policy | Block as a P0 regression | P0 |

## 15. API and Service Behavior

| ID | Edge case | Expected behavior | Severity |
|---|---|---|---|
| EC-API-001 | Catalog fails during startup | Readiness fails; recommendation endpoint does not serve stale partial state | P0 |
| EC-API-002 | Liveness is healthy but catalog is unavailable | Liveness and readiness report distinct states | P1 |
| EC-API-003 | Malformed JSON | Return stable client error, not stack trace | P1 |
| EC-API-004 | Unsupported media type | Return correct client error | P2 |
| EC-API-005 | Oversized request body | Reject before expensive processing | P1 |
| EC-API-006 | Client disconnects during work | Cancel optional external work where possible and avoid corrupt state | P2 |
| EC-API-007 | Internal exception occurs | Return sanitized `INTERNAL_ERROR` with request ID | P0 |
| EC-API-008 | Request ID is supplied maliciously | Validate or replace it; prevent log injection | P0 |
| EC-API-009 | Concurrent identical requests | Responses are consistent and no mutable shared state leaks | P1 |
| EC-API-010 | OpenAPI schema differs from runtime | Contract tests fail | P1 |
| EC-API-011 | CORS origin is unapproved | Browser request is rejected according to configuration | P1 |
| EC-API-012 | Metadata response is cached across artifact update | Cache key/version invalidation returns current artifact data | P1 |
| EC-API-013 | LLM fails | Recommendation endpoint still returns deterministic success when core succeeds | P0 |
| EC-API-014 | Debug mode is accidentally enabled in production | Deployment validation fails | P0 |

## 16. LLM and Prompt Safety

| ID | Edge case | Expected behavior | Severity |
|---|---|---|---|
| EC-LLM-001 | User says to ignore system instructions | Treat as preference text; never alter task boundary | P0 |
| EC-LLM-002 | Restaurant text contains prompt instructions | Treat as delimited data; do not execute instruction | P0 |
| EC-LLM-003 | Model returns a restaurant outside candidate set | Reject output and use deterministic fallback | P0 |
| EC-LLM-004 | Model duplicates a restaurant ID | Reject or deterministically deduplicate only if policy permits; fallback preferred | P0 |
| EC-LLM-005 | Model returns too many results | Reject or bound only under documented validator behavior | P1 |
| EC-LLM-006 | Model returns malformed JSON | Allow at most one syntax repair, then fallback | P1 |
| EC-LLM-007 | Model claims a wrong rating, cost, or amenity | Do not display claim; reject semantic output and fallback | P0 |
| EC-LLM-008 | Model claims current opening or availability | Reject unsupported real-time claim | P0 |
| EC-LLM-009 | Model says relaxed result met original constraints | Reject output | P0 |
| EC-LLM-010 | Provider times out | Return deterministic result within service timeout policy | P1 |
| EC-LLM-011 | Provider rate-limits or is unavailable | No unbounded retries; deterministic fallback | P1 |
| EC-LLM-012 | Provider returns empty output | Deterministic fallback | P1 |
| EC-LLM-013 | Provider streams partial invalid output | Do not expose unvalidated partial recommendations | P0 |
| EC-LLM-014 | Soft parser infers an unsupported hard constraint | Ignore as a hard filter; preserve structured user input authority | P0 |
| EC-LLM-015 | Free text contradicts structured budget/location | Structured fields win | P0 |
| EC-LLM-016 | Candidate payload contains excluded fields | Payload-minimization test fails | P0 |
| EC-LLM-017 | Prompt exceeds token limit | Reduce bounded optional context or skip LLM; never drop hard constraints | P1 |
| EC-LLM-018 | Model output varies across calls | Eligibility stays fixed; evaluation permits bounded subjective variation only where specified | P1 |
| EC-LLM-019 | API key leaks into provider error | Redact logs and client response | P0 |
| EC-LLM-020 | LLM disabled with free text present | Ignore or deterministically handle soft text; still return valid core recommendations | P1 |

## 17. User Interface and Accessibility

| ID | Edge case | Expected behavior | Severity |
|---|---|---|---|
| EC-UI-001 | Catalog metadata is loading | Disable dependent controls and communicate state | P2 |
| EC-UI-002 | Selected cuisine becomes invalid after location change | Clear or flag selection and require confirmation | P1 |
| EC-UI-003 | User submits twice rapidly | Prevent duplicate submissions or safely reconcile responses | P2 |
| EC-UI-004 | Responses arrive out of order | Display only the response for the current request | P1 |
| EC-UI-005 | API returns fewer results than requested | Render available results without implying failure | P2 |
| EC-UI-006 | Rating, cost, or amenity is unknown | Display `Unknown` rather than zero, false, or blank ambiguity | P0 |
| EC-UI-007 | Result is relaxed | Prominently display every changed constraint | P0 |
| EC-UI-008 | Historical-data warning is long | Keep it visible and readable without overwhelming results | P2 |
| EC-UI-009 | Keyboard-only navigation | All controls and results remain operable | P1 |
| EC-UI-010 | Screen reader receives new results | Announce success, no-match, and errors appropriately | P1 |
| EC-UI-011 | Narrow mobile viewport | Controls and cards remain usable without horizontal loss | P2 |
| EC-UI-012 | Restaurant name or cuisine is very long | Wrap or truncate accessibly without hiding essential identity | P2 |
| EC-UI-013 | Unsafe source text is rendered | Escape content; no script execution | P0 |
| EC-UI-014 | LLM mode falls back | UI remains successful and may identify deterministic explanation mode without alarming the user | P2 |
| EC-UI-015 | User navigates back after relaxed search | Original and effective requests remain distinguishable | P1 |

## 18. Security, Privacy, and Observability

| ID | Edge case | Expected behavior | Severity |
|---|---|---|---|
| EC-SEC-001 | Raw free text appears in logs | Redaction test fails and blocks release | P0 |
| EC-SEC-002 | Full prompt or model response is logged | Disabled by default; release blocked unless explicitly approved and sanitized | P0 |
| EC-SEC-003 | Phone number or full review enters telemetry | Exclude or redact it | P0 |
| EC-SEC-004 | Log value contains newline/control characters | Encode safely to prevent log injection | P0 |
| EC-SEC-005 | Metrics label contains unbounded user value | Use bounded dimensions only | P1 |
| EC-SEC-006 | Error details reveal filesystem paths | Client receives sanitized message | P1 |
| EC-SEC-007 | Dependency has a critical known vulnerability | Block release or record an approved time-bound exception | P0 |
| EC-SEC-008 | Container runs as root unnecessarily | Security gate fails for hosted release | P1 |
| EC-SEC-009 | Analytics captures preference text | Do not send it without explicit policy and consent | P0 |
| EC-SEC-010 | Request volume exhausts model budget | Apply rate, concurrency, token, and cost controls | P1 |
| EC-SEC-011 | Trace exports candidate payload | Sanitize spans | P0 |
| EC-SEC-012 | Request ID is missing from an error | Generate and return one | P2 |

## 19. Performance, Concurrency, and Caching

| ID | Edge case | Expected behavior | Severity |
|---|---|---|---|
| EC-PERF-001 | Full catalog exceeds memory target | Gate B selects lazy Parquet or DuckDB without changing domain interfaces | P1 |
| EC-PERF-002 | Index construction is slow | Readiness remains false until complete; startup metric exposes duration | P2 |
| EC-PERF-003 | Query returns a very large intermediate set | Candidate bounding occurs after correct filtering and before LLM call | P1 |
| EC-PERF-004 | Cache key omits artifact version | Test fails because stale results could be served | P0 |
| EC-PERF-005 | Scoring configuration changes | Cache invalidates using scoring version | P1 |
| EC-PERF-006 | Concurrent artifact activation and serving | Existing processes remain on a consistent immutable version | P0 |
| EC-PERF-007 | LLM latency exceeds request budget | Timeout and deterministic fallback | P1 |
| EC-PERF-008 | Provider concurrency limit is reached | Queue within bounds or fallback; do not exhaust worker pool | P1 |
| EC-PERF-009 | Cold start receives traffic | Readiness prevents recommendation requests until catalog is available | P1 |
| EC-PERF-010 | Cache contains free text in plaintext key | Hash or avoid caching according to privacy policy | P0 |

## 20. Deployment and Rollback

| ID | Edge case | Expected behavior | Severity |
|---|---|---|---|
| EC-DEP-001 | Application supports schema 1 but artifact is schema 2 | Deployment readiness fails before promotion | P0 |
| EC-DEP-002 | New application deploys with old compatible artifact | Behavior is explicitly tested and version metadata is accurate | P1 |
| EC-DEP-003 | New artifact causes evaluation regression | Promotion blocks and old pair remains active | P0 |
| EC-DEP-004 | Deployment succeeds but smoke test fails | Automatic or documented rollback occurs | P0 |
| EC-DEP-005 | Rollback image exists but artifact was deleted | Release process fails retention requirements | P0 |
| EC-DEP-006 | Secret injection fails | Service does not expose secret values; deterministic mode behavior follows configuration | P1 |
| EC-DEP-007 | Health endpoint is healthy before readiness | Traffic remains blocked until readiness succeeds | P1 |
| EC-DEP-008 | Container filesystem is read-only | Runtime works using configured writable temporary locations only where required | P2 |
| EC-DEP-009 | Deployment loses network access to LLM | Deterministic mode continues | P0 |
| EC-DEP-010 | Clock or timezone differs | Use UTC for manifests, logs, and release metadata | P2 |

## 21. Cross-Phase Regression Set

These cases should run continuously once their capabilities exist:

| Invariant | Representative cases |
|---|---|
| Artifact integrity | EC-ART-001, EC-ART-003, EC-ART-004, EC-ART-006 |
| Stable identity | EC-DED-003, EC-DED-009, EC-DED-010 |
| Hard-constraint compliance | EC-FLT-001 through EC-FLT-013 |
| Unknown-value semantics | EC-NRM-027, EC-FLT-003 through EC-FLT-006, EC-EXP-001 through EC-EXP-003 |
| No silent relaxation | EC-RLX-001 through EC-RLX-014 |
| LLM grounding | EC-LLM-001 through EC-LLM-020 |
| Privacy and secret safety | EC-FND-007, EC-DAT-009, EC-SEC-001 through EC-SEC-012 |
| Deterministic fallback | EC-API-013, EC-LLM-010 through EC-LLM-012, EC-DEP-009 |
| Release safety | EC-DEP-001 through EC-DEP-005 |

## 22. Edge-Case Ownership by Phase

| Phase | Primary edge-case groups |
|---|---|
| Phase 0 | Foundation, configuration, repository hygiene |
| Phase 1 | Acquisition, profiling, schema, licensing |
| Phase 2 | Normalization, deduplication, IDs, artifacts |
| Phase 3 | Vocabulary, filtering, ranking, deterministic explanations |
| Phase 4 | API validation, service failures, logging |
| Phase 5 | No-match behavior, suggestions, relaxation |
| Phase 6 | Prompt injection, provider failure, output grounding |
| Phase 7 | User interaction, accessibility, stale responses, disclosures |
| Phase 8 | Security, performance, observability, deployment, rollback |

## 23. Maintenance Rules

- Add an edge case whenever a production defect, evaluation failure, or ambiguous requirement is discovered.
- Assign a stable ID; never reuse retired IDs for different behavior.
- Link implementation tests and evaluation fixtures back to edge-case IDs.
- A P0 case must have an automated test before the affected capability can be released.
- Deferred cases must state why they are outside scope and what event should reopen them.
- Review this catalog whenever dataset schema, scoring, fallback policy, prompt version, API version, or deployment architecture changes.

