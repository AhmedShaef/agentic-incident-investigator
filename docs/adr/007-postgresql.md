# ADR-007: PostgreSQL persistence

Status: Proposed

Validation milestone: M08

## Context

Investigation state, reports and tool traces need durable, scoped storage.

## Decision

Use PostgreSQL behind persistence interfaces; select compatible checkpoint support and define migrations and recovery tests.

## Alternatives considered

SQLite; in-memory-only persistence.

## Consequences

Requires a local service and schema lifecycle; no database-dependent unit tests.
