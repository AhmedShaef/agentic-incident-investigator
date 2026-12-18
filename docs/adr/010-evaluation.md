# ADR-010: Evidence-based AI evaluation

Status: Proposed

Validation milestone: M11

## Context

A convincing portfolio project needs reproducible measurements rather than unsupported accuracy claims.

## Decision

Use held-out fixtures, deterministic test doubles, baseline comparisons and report/citation validation. Record results and limitations at release.

## Alternatives considered

A demo without metrics; unverified model self-grading.

## Consequences

Synthetic results do not establish real-world production performance; live model evaluation may vary.
