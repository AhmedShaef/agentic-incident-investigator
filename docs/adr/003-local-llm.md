# ADR-003: Local LLM inference

Status: Proposed

Validation milestone: M05

## Context

Investigation data may be sensitive and paid model APIs are not necessary for the MVP.

## Decision

Use an Ollama adapter with configurable model and endpoint, typed outputs and explicit timeouts. Select the actual model after tool-call capability and resource tests.

## Alternatives considered

Hosted inference API; training a model from scratch.

## Consequences

Local model quality and available hardware constrain performance; local inference is not a complete privacy guarantee.
