# ADR-002: Python 3.12 and uv

Status: Accepted for foundation

Validation milestone: M01

## Context

The system requires a reproducible environment and compatibility across ML and LLM dependencies.

## Decision

Use Python 3.12, a src-layout package, pyproject.toml and committed uv.lock. Use Ruff, mypy and pytest for local checks.

## Alternatives considered

System Python; manually maintained unpinned requirements.

## Consequences

The interpreter baseline is intentionally narrow; dependency upgrades require compatibility checks.
