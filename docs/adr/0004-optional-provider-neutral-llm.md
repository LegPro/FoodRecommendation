# ADR-004: Keep LLM Integration Optional and Provider-Neutral

- **Status:** Accepted
- **Date:** 2026-06-13

## Context

LLM providers introduce cost, latency, availability, privacy, and vendor-specific behavior. The product still needs useful recommendations when no provider is configured.

## Decision

Default to `LLM_MODE=disabled`. Later provider implementations must sit behind an application-owned interface, use structured output, and fall back to deterministic recommendations on any provider or validation failure.

## Consequences

- Local development and CI require no credentials or provider access.
- Provider selection can change without altering domain eligibility.
- Prompt, provider, model, and validation behavior must be versioned and evaluated.

