# ADR-005: Isolation Forest baseline

Status: Proposed

Validation milestone: M03

## Context

Anomaly labels may be sparse, and the MVP needs a classical ML component that can be measured.

## Decision

Train Isolation Forest on baseline windows and compare with a simple threshold method on held-out incidents.

## Alternatives considered

Threshold-only detection; supervised deep learning.

## Consequences

Anomaly scores are not root-cause evidence by themselves; feature quality and data leakage require evaluation.
