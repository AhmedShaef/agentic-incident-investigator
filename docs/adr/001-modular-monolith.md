# ADR-001: Modular monolith

Status: Accepted for foundation

Validation milestone: M01

## Context

A one-week portfolio MVP needs clear boundaries without distributed-system operational overhead.

## Decision

Use a single Python application with explicit internal modules and replaceable adapters. Keep the frontend and supporting infrastructure separate processes as necessary.

## Alternatives considered

Microservices; one undifferentiated application.

## Consequences

Simpler local testing and deployment; module boundaries must be enforced in code. Scale-out and independent deployments are deferred.
