import json
from datetime import UTC, datetime

import pytest

from incident_investigator.core.models import Severity
from incident_investigator.ingestion.parser import InvalidEvent, parse_line
from incident_investigator.ingestion.pipeline import canonical_event, evidence_id, ingest
from incident_investigator.ingestion.redactor import redact


def raw(**changes: object) -> str:
    record: dict[str, object] = {
        "event_id": "evt-1",
        "timestamp": "2026-01-01T03:00:00+03:00",
        "service": "PAYMENTS",
        "severity": "warn",
        "message": "request completed",
        "latency_ms": 42,
    }
    record.update(changes)
    return json.dumps(record)


def test_normalization_and_round_trip() -> None:
    event = parse_line(raw())
    assert event.timestamp == datetime(2026, 1, 1, tzinfo=UTC)
    assert event.service == "payments"
    assert event.severity == Severity.WARNING
    assert event.latency_ms == 42.0
    assert parse_line(canonical_event(event)) == event
    assert evidence_id(event) == evidence_id(parse_line(canonical_event(event)))


@pytest.mark.parametrize(
    ("field", "value", "code"),
    [
        ("timestamp", "2026-01-01T00:00:00", "invalid_timestamp"),
        ("timestamp", "2026-02-30T00:00:00Z", "invalid_timestamp"),
        ("timestamp", "2026-01-01T00:00:00+01:99", "invalid_timestamp"),
        ("timestamp", "0001-01-01T00:00:00+01:00", "invalid_timestamp"),
        ("severity", "fatal", "invalid_severity"),
        ("service", "bad service", "invalid_service"),
        ("event_id", "x/y", "invalid_event_id"),
        ("latency_ms", True, "invalid_latency"),
        ("latency_ms", -1, "invalid_latency"),
        ("latency_ms", 10**400, "invalid_latency"),
        ("latency_ms", "42", "invalid_latency"),
        ("latency_ms", 3_600_001, "invalid_latency"),
        ("message", "", "invalid_message"),
        ("message", "line\nline", "invalid_message"),
        ("message", "\ud800", "invalid_message"),
        ("message", "a" * 4097, "invalid_message"),
    ],
)
def test_invalid_values(field: str, value: object, code: str) -> None:
    with pytest.raises(InvalidEvent, match=code):
        parse_line(raw(**{field: value}))


@pytest.mark.parametrize(
    ("line", "code"),
    [
        ("{", "invalid_json"),
        ("[]", "invalid_object"),
        ("{}", "missing_field"),
        ('{"a":1,"a":2}', "duplicate_json_key"),
        ('{"a":NaN}', "invalid_json_number"),
        (" " * 65_537, "line_too_long"),
        (raw(extra="sensitive"), "unknown_field"),
    ],
)
def test_invalid_documents(line: str, code: str) -> None:
    result = ingest([line])
    assert not result.evidence
    assert len(result.issues) == 1
    assert result.issues[0].code == code
    assert result.issues[0].line == 1


@pytest.mark.parametrize(
    ("message", "secret"),
    [
        ("password=hunter2", "hunter2"),
        ('"api_key": "sample secret"', "sample secret"),
        ("Authorization: Bearer ey.fake.token", "ey.fake.token"),
        ("Basic dXNlcjpwYXNz", "dXNlcjpwYXNz"),
        ("email user@example.org", "user@example.org"),
        ("postgres://user:example@localhost/db", "user:example"),
    ],
)
def test_redaction(message: str, secret: str) -> None:
    sanitized = redact(message)
    assert secret not in sanitized
    assert "[REDACTED]" in sanitized
    assert redact(sanitized) == sanitized
    assert secret not in canonical_event(parse_line(raw(message=message)))


def test_duplicates_conflicts_and_safe_diagnostics() -> None:
    first = raw(message="password=example-secret")
    duplicate = raw(timestamp="2026-01-01T00:00:00Z", message="password=another-secret")
    conflict = raw(message="different symptom")
    result = ingest([first, duplicate, conflict, "bad raw-secret"])
    assert len(result.evidence) == 1
    assert result.duplicates == 1
    assert [issue.code for issue in result.issues] == ["conflicting_event_id", "invalid_json"]
    assert [issue.line for issue in result.issues] == [3, 4]
    assert "secret" not in repr(result)
    item = result.evidence[0]
    assert item.evidence_id == evidence_id(item.event)


def test_order_and_distinct_ids() -> None:
    lines = [raw(event_id="evt-2"), raw(event_id="evt-1")]
    assert ingest(lines).evidence == ingest(reversed(lines)).evidence
    assert len({item.evidence_id for item in ingest(lines).evidence}) == 2
