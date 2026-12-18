"""Canonical serialization, content-addressed evidence and batch deduplication."""

import hashlib
import json
from collections.abc import Iterable

from incident_investigator.core.models import Evidence, IngestionIssue, IngestionResult, LogEvent
from incident_investigator.ingestion.parser import InvalidEvent, parse_line


def canonical_event(event: LogEvent) -> str:
    """Stable UTF-8 JSON representation for sanitized events."""
    return json.dumps(
        {
            "event_id": event.source_id,
            "timestamp": event.timestamp.isoformat(),
            "service": event.service,
            "severity": event.severity.value,
            "message": event.message,
            "latency_ms": event.latency_ms,
        },
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=True,
        allow_nan=False,
    )


def evidence_id(event: LogEvent) -> str:
    return "ev-" + hashlib.sha256(canonical_event(event).encode("utf-8")).hexdigest()


def ingest(lines: Iterable[str]) -> IngestionResult:
    """Deduplicate normalized events; report conflicting IDs without exposing text."""
    accepted: dict[str, Evidence] = {}
    issues: list[IngestionIssue] = []
    duplicates = 0
    for number, line in enumerate(lines, start=1):
        try:
            event = parse_line(line)
        except InvalidEvent as error:
            issues.append(IngestionIssue(number, str(error)))
            continue
        key = evidence_id(event)
        previous = accepted.get(event.source_id)
        if previous is not None:
            if previous.evidence_id == key:
                duplicates += 1
            else:
                issues.append(IngestionIssue(number, "conflicting_event_id"))
            continue
        accepted[event.source_id] = Evidence(key, event)
    ordered = sorted(accepted.values(), key=lambda item: (item.event.timestamp, item.evidence_id))
    return IngestionResult(tuple(ordered), tuple(issues), duplicates)
