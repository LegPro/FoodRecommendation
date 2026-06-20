# Phase 3 Recommendation Core Summary

On June 20, 2026, the deterministic core loaded the active Phase 2 artifact and served representative CLI recommendations without an API or LLM.

| Metric | Result |
|---|---:|
| Served restaurants | 12,460 |
| Candidate bound | 20 |
| Catalog load duration | 1,072 ms |
| Process working set after load | 155,181,056 bytes |
| Metadata p95 | 0.103 ms |
| Recommendation p95 | 11.812 ms |
| Hard-constraint violations | 0 |
| Unknown values satisfying positive constraints | 0 |
| Unsupported explanation facts | 0 |

The accepted serving-store decision is to keep the in-memory Parquet-backed catalog for Phase 4. The catalog is small, metadata queries are far below the 100 ms target, and deterministic recommendations are far below the 300 ms p95 target.

Representative CLI command:

```powershell
restaurant-recommender recommend --location Indiranagar --cuisine Italian --max-cost 1200 --min-rating 4.0 --count 3 --free-text "pasta cafe"
```

The command returned three grounded recommendations, including artifact version `341f95c24fd4af22`, scoring version `1.0`, reason codes, score breakdowns, filter-stage counts, and the static historical dataset warning.
