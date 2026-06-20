# ADR-001: Use a Modular Monolith

- **Status:** Accepted
- **Date:** 2026-06-13

## Context

The first release has one synchronous recommendation workflow, a static catalog, modest expected traffic, and no demonstrated need for independently scaled services.

## Decision

Build one deployable Python application with explicit domain, application, interface, ingestion, and infrastructure modules. The offline ingestion command and online service may run as separate processes from the same package.

## Consequences

- Local development, testing, and deployment remain simple.
- Module boundaries must be enforced through imports and tests rather than network contracts.
- Components can be extracted later only when measured scaling or ownership needs justify it.

