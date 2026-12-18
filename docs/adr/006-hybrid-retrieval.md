# ADR-006: Hybrid retrieval with Qdrant

Status: Proposed

Validation milestone: M04

## Context

Exact error identifiers and semantic runbook matches both matter for incident evidence.

## Decision

Use transformer embeddings with Qdrant and lexical retrieval; combine ranks using a documented deterministic strategy and preserve evidence IDs.

## Alternatives considered

Vector-only search; lexical-only search; an in-memory index.

## Consequences

Additional indexing and evaluation complexity; retrieval relevance is not evidence of causation.
