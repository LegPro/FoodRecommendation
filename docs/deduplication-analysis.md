# Deduplication Analysis

## Finding

The source contains no byte-for-byte duplicate rows, but almost all restaurants appear repeatedly because the same establishment is listed under multiple categories, city pages, or URL contexts.

The complete profile found:

- 10,293 canonical URL groups covering 49,557 rows;
- 10,308 name/address groups covering 49,533 rows;
- 10,243 name/location groups covering 49,828 rows;
- 1,225 normalized names occurring in more than one primary location.

## Representative Patterns

Single establishments can appear many times with changing URL query context and occasional value drift:

| Restaurant | Primary location | Rows | Observed issue |
|---|---|---:|---|
| Hammered | Cunningham Road | 34 | Rating formatting and snapshot drift |
| Dolci Desserts | Cunningham Road | 25 | Repeated listing contexts |
| The Chocolate Heaven | Commercial Street | 24 | Repeated `NEW` rows |
| Berrylicious Cafe | MG Road | 22 | Conflicting rating and cost snapshots |

Names alone cannot identify an establishment. For example, Cafe Coffee Day appears across 34 locations, Domino's Pizza across 30, and Pizza Hut across 29 in this source.

## Accepted Phase 2 Identity Hierarchy

1. Canonical source URL with query and fragment removed, when structurally valid.
2. Normalized name plus normalized full address.
3. Normalized name plus normalized location plus normalized phone during offline staging only.
4. Normalized name plus location only when address or other independent evidence agrees.

Phone may assist offline duplicate evidence but is never included in the serving artifact or logs.

## Merge Rules

- Never merge records across clearly different primary locations.
- Never merge solely because normalized names match.
- Union cuisines, restaurant types, and popular dishes.
- Use the most frequently observed non-null categorical value and record ties/conflicts.
- Use median valid cost for a confirmed establishment and record the source range.
- For rating snapshots, prefer the valid observation with the highest vote count unless Phase 2 establishes that rows are independent measurements.
- Preserve source-row count, source URLs, and conflict-field names.
- Detect stable-ID collisions between different canonical identities and fail the artifact build.

## Review Requirement

Phase 2 must include fixtures for chain branches, shared phone numbers, address punctuation, conflicting costs, conflicting ratings, and source-row reordering. Any policy change that sharply alters served establishment count triggers quality review.

