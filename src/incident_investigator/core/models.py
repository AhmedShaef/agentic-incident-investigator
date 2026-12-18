"""Immutable, sanitized event and evidence contracts."""

from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum


class Severity(StrEnum):
    DEBUG = "DEBUG"
    INFO = "INFO"
    WARNING = "WARNING"
    ERROR = "ERROR"
    CRITICAL = "CRITICAL"


@dataclass(frozen=True, slots=True)
class LogEvent:
    """Normalized event. Instances from ingestion contain sanitized messages."""

    source_id: str
    timestamp: datetime
    service: str
    severity: Severity
    message: str
    latency_ms: float | None


@dataclass(frozen=True, slots=True)
class Evidence:
    """Content-addressed reference to a sanitized event, not a raw secret-bearing log."""

    evidence_id: str
    event: LogEvent


@dataclass(frozen=True, slots=True)
class IngestionIssue:
    """Safe diagnostic: line number and fixed error code, never source text."""

    line: int
    code: str


@dataclass(frozen=True, slots=True)
class IngestionResult:
    evidence: tuple[Evidence, ...]
    issues: tuple[IngestionIssue, ...]
    duplicates: int
