# Dataset, Schema, and Parsing Policy

## Source Suitability

The pinned dataset is technically suitable for building and evaluating a local educational prototype. Its schema matches the expected 17 fields, all core parsers have complete observed-format coverage, and the file checksum is reproducible.

It is not approved for redistribution or commercial production use. See [license-and-attribution.md](./license-and-attribution.md).

## Field Decisions

The executable field mapping is defined in `src/restaurant_recommender/ingestion/schema.py`; artifact schema version 1 is in `config/artifact-schema.v1.json`.

Key decisions:

- `location` is the authoritative location filter.
- `listed_in(city)` becomes optional `listing_area`; it cannot silently replace location.
- `cuisines` is required for positive cuisine matching.
- rating and cost are optional, but unknown values cannot satisfy minimum-rating or maximum-budget constraints.
- online order and table booking are tri-state booleans.
- phone is excluded.
- raw reviews and menu items are deferred and excluded from serving schema version 1.
- `listed_in(type)` is excluded because it describes the source listing category, not the restaurant's intrinsic type.

## Parsing Rules

### Ratings

- Accept scalar ratings with optional `/5` and whitespace, such as `4.1/5` and `4.1 /5`.
- `NEW`, `-`, empty, and null become unknown.
- Values outside 0 to 5 or unsupported formats are invalid.

### Votes

- Accept non-negative integer text only.
- Missing becomes unknown during staging; Phase 2 must decide whether a missing vote count is rejected or represented separately.
- Decimal, negative, or non-numeric values are invalid.

### Cost for Two

- Accept non-negative scalar integer values with commas and optional `INR` or rupee symbol.
- Missing becomes unknown.
- Zero is parsable but must be quality-reviewed if observed.
- Ranges such as `800-1000` are invalid because choosing a bound would silently alter meaning.

### Booleans

- Case-insensitive `Yes` and `No` become true and false.
- Empty, null, `-`, and other accepted missing markers become unknown.
- Unknown is not equivalent to false.

### Text and Lists

- Apply Unicode NFKC normalization, trim, and collapse whitespace.
- Matching keys are case-folded and conservatively punctuation-normalized.
- Comma-separated cuisines, types, and dishes are trimmed and deduplicated.
- Empty tokens are discarded.
- Ambiguous cuisine names containing delimiter commas require source-specific review rather than silent correction.

## Retention and Diagnostics

The offline staging process may retain original non-sensitive source values long enough to diagnose parsing failures. Published reports contain only aggregate statistics and bounded malformed examples from rating, vote, cost, and boolean fields.

Phone values and raw review/menu content must not appear in logs, profiles, fixtures derived from production data, or the serving artifact.

## Initial Quality Thresholds

Versioned thresholds are in `config/quality-thresholds.v1.json`. They enforce:

- source row count within 10% of the 51,717-row baseline;
- required source columns;
- bounded missing ratios for name, location, cuisine, and cost;
- bounded invalid ratios for parsed scalar fields;
- warnings for unusually high duplicate grouping;
- warnings when key vocabulary counts grow by more than 25% from baseline.

Threshold changes require a new version and a reviewed profile comparison.

