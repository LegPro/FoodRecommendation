# Phase Evaluation Guide

This directory contains one `eval.md` for every phase in [implementation-plan.md](../implementation-plan.md).

## Evaluation Index

| Phase | Evaluation document | Promotion decision |
|---|---|---|
| 0. Project Foundation | [phase-0/eval.md](./phase-0/eval.md) | Project is reproducibly installable and quality checks pass |
| 1. Dataset Discovery | [phase-1/eval.md](./phase-1/eval.md) | Dataset, schema, license, and policies are accepted |
| 2. Artifact Pipeline | [phase-2/eval.md](./phase-2/eval.md) | Versioned artifact builds deterministically and safely |
| 3. Deterministic Core | [phase-3/eval.md](./phase-3/eval.md) | Recommendations obey constraints and are deterministic |
| 4. API Service | [phase-4/eval.md](./phase-4/eval.md) | HTTP contracts are stable, bounded, and sanitized |
| 5. Fallbacks | [phase-5/eval.md](./phase-5/eval.md) | No-match and relaxation behavior is explicit and correct |
| 6. LLM Enhancement | [phase-6/eval.md](./phase-6/eval.md) | LLM adds value without grounding or reliability regressions |
| 7. User Interface | [phase-7/eval.md](./phase-7/eval.md) | Core user journeys are usable and accessible |
| 8. Release | [phase-8/eval.md](./phase-8/eval.md) | Release meets quality, security, performance, and rollback gates |

## Common Evaluation Rules

1. Evaluations run against named application, artifact, schema, scoring, prompt, and fixture versions where applicable.
2. Evidence must be reproducible from documented commands.
3. P0 failures in [edgecase.md](../edgecase.md) block promotion.
4. Zero-tolerance metrics must be measured exactly, not sampled informally.
5. A waived non-zero-tolerance failure requires an owner, rationale, expiry/review date, and follow-up item.
6. Phase promotion reports record `PASS`, `CONDITIONAL PASS`, or `FAIL`.
7. `CONDITIONAL PASS` is prohibited when a P0 invariant or explicit zero-tolerance threshold fails.

## Standard Evaluation Record

Each phase report should record:

```text
Phase:
Evaluation date:
Evaluator:
Application revision:
Artifact revision/checksum:
Fixture/evaluation-suite version:
Commands executed:
Passed criteria:
Failed criteria:
Accepted risks:
Decision: PASS | CONDITIONAL PASS | FAIL
Approver:
```

