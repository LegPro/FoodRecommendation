# Phase 5 Evaluation: No-Match and Constraint Relaxation

## Objective

Prove that zero-result and low-result searches produce useful outcomes without silently weakening user constraints.

## Scope

Evaluate fallback policy, fallback planner, exact/relaxed/no-match/suggestion modes, permission semantics, typo suggestions, low-result behavior, and extended API contracts.

## Required Inputs

- versioned fallback policy;
- fixture catalog designed to trigger every relaxation step;
- API and orchestrator tests;
- original/effective request comparison helpers;
- curated no-match and low-result cases.

## Evaluation Criteria

| ID | Criterion | Method | Pass threshold |
|---|---|---|---|
| P5-E01 | No permission, no relaxation | Submit no-match request with relaxation false | 100% suggestions-only behavior |
| P5-E02 | Deterministic fallback order | Trigger multiple possible relaxations | Order always matches policy |
| P5-E03 | Policy bounds | Force rating/budget floors and caps | Planner never exceeds limits |
| P5-E04 | Immutable original request | Compare before and after planning | 100% unchanged |
| P5-E05 | Effective-request compliance | Validate every relaxed candidate | 100% satisfies effective constraints |
| P5-E06 | Complete disclosures | Compare applied changes to response | 100% of changes disclosed |
| P5-E07 | Correct response mode | Run exact, relaxed, no-match, suggestion cases | 100% correctly labelled |
| P5-E08 | Low-result behavior | Request more than exact count | Exact results returned without fill-driven relaxation |
| P5-E09 | Fuzzy suggestions | Test typos and ambiguous values | Suggestions never become selections automatically |
| P5-E10 | Location protection | Trigger nearby-location opportunity | No automatic location change |
| P5-E11 | Unsupported broadening | Use cuisine without approved parent | No invented category |
| P5-E12 | API contract | Validate original/effective requests and relaxation records | Contract tests pass |

## Mandatory Scenario Set

- no exact results with `allow_relaxation=false`;
- no exact results with each individually permitted relaxation;
- several sequential relaxations;
- configured floor/cap reached;
- exact results fewer than requested;
- exact results available alongside optional relaxed suggestions;
- unknown location and cuisine typo;
- ambiguous alias;
- no policy-safe relaxation;
- attempted automatic budget or location change;
- relaxed query that still has no results.

Evaluate all `EC-RLX-*` cases plus `EC-REQ-008` through `EC-REQ-012`.

## Zero-Tolerance Metrics

- silent constraint changes: 0;
- undisclosed applied relaxations: 0;
- original-request mutation: 0;
- relaxed candidates violating effective constraints: 0;
- exact candidates mislabelled as relaxed or vice versa: 0;
- automatic location substitution: 0.

## Usability Review

For every no-match response, a reviewer should be able to answer:

1. What original constraints were used?
2. Were any matches found?
3. What change is proposed or applied?
4. Did the user authorize it?
5. What effective constraints produced the returned restaurants?

All five answers must be clear from the response alone.

## Promotion Gate

`PASS` requires P5-E01 through P5-E12, all zero-tolerance metrics, and complete coverage of the configured fallback policy. Silent relaxation cannot receive a waiver.

