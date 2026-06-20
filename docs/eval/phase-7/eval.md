# Phase 7 Evaluation: User Interface

## Objective

Prove that users can complete exact, no-match, and relaxed recommendation journeys while clearly understanding facts, unknowns, interpretations, and constraint changes.

## Scope

Evaluate structured controls, catalog-dependent selection, result rendering, no-match interactions, loading/error states, deterministic fallback, accessibility, responsive behavior, and privacy-safe UI telemetry.

## Required Inputs

- stable Phase 5 API and fixture responses;
- LLM and deterministic response variants if Phase 6 ships;
- supported browser/viewport matrix;
- accessibility test tooling;
- end-to-end test environment.

## Evaluation Criteria

| ID | Criterion | Method | Pass threshold |
|---|---|---|---|
| P7-E01 | Exact journey | Complete search from form to results | 100% critical-path success |
| P7-E02 | No-match journey | Submit impossible constraints | Clear no-match and actionable suggestions |
| P7-E03 | Relaxed journey | Authorize and apply a relaxation | Every change remains visible |
| P7-E04 | Input semantics | Review labels and controls | Budget clearly means cost for two; optional fields are clear |
| P7-E05 | Unknown-data rendering | Render missing rating/cost/amenities | Always shown as unknown, never zero/false |
| P7-E06 | Historical-data disclosure | Inspect all result modes | Warning visible and understandable |
| P7-E07 | Stale response safety | Issue overlapping requests | Only current request result is displayed |
| P7-E08 | Error and fallback states | Simulate API and LLM failures | Actionable UI; deterministic fallback remains usable |
| P7-E09 | Keyboard accessibility | Navigate all core journeys | No keyboard trap; all actions reachable |
| P7-E10 | Screen-reader semantics | Run automated/manual checks | Labels, errors, and result updates are announced |
| P7-E11 | Visual accessibility | Automated and manual contrast/focus review | No critical or serious violations |
| P7-E12 | Responsive behavior | Test supported viewport matrix | No loss of essential content or controls |
| P7-E13 | Unsafe text rendering | Inject markup/control text | 0 script execution or unsafe rendering |
| P7-E14 | Telemetry privacy | Inspect analytics events | 0 raw free text or full restaurant payloads |

## Mandatory User Journeys

1. Valid exact search with five results.
2. Valid exact search with fewer results than requested.
3. No exact results and relaxation not authorized.
4. User reviews and accepts one proposed change.
5. Unknown location with suggested canonical values.
6. Unknown cuisine and ambiguous alias.
7. Results containing unknown rating, cost, and amenity values.
8. LLM timeout with deterministic response.
9. API validation error.
10. Catalog unavailable.
11. Location change invalidates selected cuisine.
12. Rapid double submission and out-of-order responses.

Evaluate all `EC-UI-*` cases plus `EC-EXP-*` and the disclosure-focused `EC-RLX-*` cases.

## Accessibility Gate

Required:

- WCAG 2.2 AA target for the implemented workflow;
- zero critical or serious automated accessibility findings;
- keyboard completion of all mandatory journeys;
- programmatic labels and associated errors for every form control;
- live announcement or focus management for result and error changes;
- visible focus and sufficient color contrast.

## Usability Review

Run task-based review with representative users or internal evaluators. A participant should be able to identify:

- which preferences were applied;
- why a restaurant was recommended;
- which facts are unknown;
- whether constraints were relaxed;
- that data may be historical.

Set the initial success threshold before testing; a suggested minimum is 90% successful task completion with no critical misunderstanding of relaxation or data freshness.

## Promotion Gate

`PASS` requires P7-E01 through P7-E14, the accessibility gate, and no P0 disclosure, privacy, or unsafe-rendering failure.

