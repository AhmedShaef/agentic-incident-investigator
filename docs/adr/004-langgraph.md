# ADR-004: Stateful LangGraph orchestration

Status: Proposed

Validation milestone: M06

## Context

An investigation may require conditional routing, repeated evidence collection and explicit termination.

## Decision

Use LangGraph with typed shared state, a supervisor, specialist nodes and a verifier. Limit graph execution and expose terminal states.

## Alternatives considered

Fixed prompt chain; unrestricted autonomous agent loop.

## Consequences

Graph behavior must be tested independently of LLM output; additional agent roles must justify their complexity.
