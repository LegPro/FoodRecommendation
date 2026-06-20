# Dataset Profile Summary

This summary is derived from the complete sanitized machine-readable profile in [dataset-profile.json](./dataset-profile.json).

## Source

| Property | Value |
|---|---|
| Hugging Face dataset | `ManikaSaini/zomato-restaurant-recommendation` |
| Pinned revision | `5738e9eda2fad49ad51c6e0ed26e761d9b947133` |
| File | `zomato.csv` |
| Bytes | 574,072,999 |
| SHA-256 | `4b0c91c37585310d509873dc399fdf739c7d222fcf7a693e4461b23d25a9d43d` |
| Upstream dataset | `himanshupoddar/zomato-bangalore-restaurants`, version 1 |
| Data current through | March 15, 2019 |

## Shape and Vocabulary

| Metric | Value |
|---|---:|
| Rows | 51,717 |
| Columns | 17 |
| Expected schema match | Yes |
| Unique restaurant names | 8,792 |
| Populated primary locations | 93 |
| Listing areas | 30 |
| Normalized cuisine tokens | 107 |
| Normalized restaurant-type tokens | 25 |

All source columns were read as strings before explicit parsing. This avoids accidental type inference changing domain semantics.

## Parsing Results

| Field | Valid | Missing/unknown | Invalid | Min | Median | P95 | Max |
|---|---:|---:|---:|---:|---:|---:|---:|
| Rating | 41,665 | 10,052 | 0 | 1.8 | 3.7 | 4.4 | 4.9 |
| Votes | 51,717 | 0 | 0 | 0 | 41 | 1,372 | 16,832 |
| Cost for two | 51,371 | 346 | 0 | 40 | 400 | 1,500 | 6,000 |
| Online order | 51,717 | 0 | 0 | false | true | true | true |
| Table booking | 51,717 | 0 | 0 | false | false | true | true |

For ratings, missing/unknown includes source nulls and recognized markers such as `NEW` and `-`. They remain unknown rather than becoming zero.

## Source Missingness

| Field | Missing | Ratio |
|---|---:|---:|
| Rating source value | 7,775 | 15.03% |
| Phone | 1,208 | 2.34% |
| Primary location | 21 | 0.04% |
| Restaurant type | 227 | 0.44% |
| Popular dishes | 28,078 | 54.29% |
| Cuisines | 45 | 0.09% |
| Cost for two | 346 | 0.67% |

`phone` is excluded from the serving artifact. `dish_liked` is optional and its high missingness prevents it from being required for recommendation.

## Large Text Fields

| Field | Median characters | P95 characters | Maximum characters |
|---|---:|---:|---:|
| Reviews | 1,170 | 53,947 | 1,284,117 |
| Menu items | 2 | 3,476 | 24,897 |

The profiler records lengths only and does not emit review, menu, or phone content. Raw reviews and menus are excluded from artifact schema version 1 because of size, prompt-injection risk, and limited proven value.

## Duplicate Evidence

| Metric | Value |
|---|---:|
| Exact duplicate rows | 0 |
| Canonical URL duplicate groups | 10,293 |
| Rows in canonical URL groups | 49,557 |
| Name/address duplicate groups | 10,308 |
| Rows in name/address groups | 49,533 |
| Name/location duplicate groups | 10,243 |
| Rows in name/location groups | 49,828 |
| Names spanning multiple locations | 1,225 |

Most records repeat the same establishment across listing categories and areas. Name-only merging is unsafe because chains such as Cafe Coffee Day, Domino's Pizza, Pizza Hut, KFC, and others span many locations.

## Processing Evidence

| Metric | Value |
|---|---:|
| Library | Polars 1.41.2 |
| Full CSV read | 0.832 seconds |
| Sanitized profile | 7.714 seconds |
| Estimated eager dataframe memory | 545.457 MiB |

## Quality Decision

The version 1 thresholds pass. One expected warning is emitted because 96.35% of rows belong to repeated name/location groups. This warning confirms that deduplication is mandatory; it is not a reason to reject the source.
