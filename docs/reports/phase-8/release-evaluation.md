# Release Evaluation Report

Suite version: `phase8.v1`
Generated: `2026-06-20T16:20:52.766618+00:00`
Artifact: `341f95c24fd4af22`
Scoring: `1.0`

## Summary

- Passed cases: 8/8
- Exact constraint compliance: 100.0%
- Candidate-set violation rate: 0.0
- Unsupported factual claim rate: 0.0
- Relaxation disclosure accuracy: 100.0%
- Deterministic repeatability: 100.0%
- No-match policy accuracy: 100.0%
- Latency p50/p95/p99 ms: 11.991/148.124/148.124

## Cases

- `P8-EXACT-ITALIAN`: PASS, mode=exact, latency=148.124 ms
- `P8-LOW-RESULT`: PASS, mode=exact, latency=10.882 ms
- `P8-SUGGESTIONS`: PASS, mode=suggestions, latency=13.099 ms
- `P8-RELAXED-BUDGET`: PASS, mode=relaxed, latency=15.068 ms
- `P8-RATING-BOUNDARY`: PASS, mode=relaxed, latency=15.425 ms
- `P8-UNKNOWN-LOCATION`: PASS, mode=None, latency=6.342 ms
- `P8-UNKNOWN-CUISINE`: PASS, mode=None, latency=4.309 ms
- `P8-LLM-DISABLED-ADVERSARIAL`: PASS, mode=exact, latency=9.383 ms
