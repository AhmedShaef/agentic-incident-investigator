# ADR-009: Read-only investigation tools

Status: Proposed

Validation milestone: M05–M07

## Context

Untrusted input and incorrect model decisions must not alter infrastructure or financial or operational records.

## Decision

Exclude remediation execution from v0.1.0. Permit only validated, scoped, bounded evidence-reading tools and advisory recommendations.

## Alternatives considered

Unrestricted tools; automatic remediation with model approval alone.

## Consequences

The MVP cannot repair incidents automatically; future write capabilities would require separate authorization and threat modeling.
