# ADR-002: Make Deterministic Filtering Authoritative

- **Status:** Accepted
- **Date:** 2026-06-13

## Context

Hard user constraints such as location, cuisine, budget, rating, and requested amenities must be applied consistently. Language models cannot guarantee exact constraint compliance or factual grounding.

## Decision

Implement eligibility and baseline ranking in deterministic application code. An LLM may interpret soft preferences, rerank an already eligible bounded set, or write explanations, but it cannot add candidates or override hard filters.

## Consequences

- The core workflow remains usable and testable without an LLM.
- Hard-constraint compliance can be evaluated as a zero-tolerance invariant.
- LLM output requires candidate-ID and factual validation before display.

