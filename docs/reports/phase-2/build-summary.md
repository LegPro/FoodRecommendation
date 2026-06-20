# Phase 2 Artifact Build Summary

On June 13, 2026, `restaurant-recommender data build` transformed the verified pinned source into an immutable Parquet serving catalog.

| Metric | Result |
|---|---:|
| Raw rows | 51,717 |
| Rejected rows | 45 |
| Staged rows | 51,672 |
| Duplicate groups | 10,282 |
| Served restaurants | 12,460 |
| Unique stable IDs | 12,460 |
| Largest duplicate group | 34 rows |
| Artifact size | 931,267 bytes |
| Build duration | 18.23 seconds |

The active artifact is `catalog-341f95c24fd4af22.parquet`, with SHA-256 `341f95c24fd4af224e193983024234ae077588bc5539eb488532a46a7c5166a3`. A second full build produced the same version and checksum with zero logical row differences.

The 45 rejected rows were limited to 24 missing cuisines and 21 missing primary locations. The served artifact has no invalid numeric ranges, duplicate IDs, raw reviews, phone numbers, or menu text. Optional values remain unknown for 2,989 ratings and 46 costs rather than being fabricated.

Conflict metrics are retained in the generated deduplication report. The largest categories were listing area (8,535 groups), votes (3,912), rating (1,405), popular dishes (878), and cuisines (520). Resolution is deterministic and branch-safe.

Generated Parquet, manifests, and operational reports remain in ignored `data/processed/`. The committed evidence is aggregate and sanitized.
