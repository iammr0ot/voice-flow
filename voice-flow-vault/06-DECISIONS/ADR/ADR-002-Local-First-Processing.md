---
type: adr
id: ADR-002
status: proposed
date: 2026-12-26
---

# ADR-002: Local-First AI Processing

## Context

Voice recordings and documents can contain
sensitive personal information.

## Decision

Use local AI inference as the default.

## Consequences

Positive:
- Improved privacy.
- Offline capability.
- No mandatory cloud API fees.

Negative:
- Hardware limitations.
- Model installation requirements.
- More complicated performance optimization.

## Status

Proposed.