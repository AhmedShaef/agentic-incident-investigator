"""Strict JSONL decoding, normalization and safe error reporting."""

import json
import math
import re
from datetime import UTC, datetime

from incident_investigator.core.models import LogEvent, Severity
from incident_investigator.ingestion.redactor import redact

MAX_LINE_CHARS = 65_536
MAX_MESSAGE_CHARS = 4096
_TOKEN = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,63}")
_TIMESTAMP = re.compile(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d{1,6})?(?:Z|[+-]\d{2}:\d{2})")
_REQUIRED = frozenset({"event_id", "timestamp", "service", "severity", "message"})
_ALLOWED = _REQUIRED | {"latency_ms"}


class InvalidEvent(ValueError):
    """A fixed diagnostic code that cannot contain raw log values."""


def _unique_object(pairs: list[tuple[str, object]]) -> dict[str, object]:
    result: dict[str, object] = {}
    for key, value in pairs:
        if key in result:
            raise InvalidEvent("duplicate_json_key")
        result[key] = value
    return result


def _reject_constant(_: str) -> None:
    raise InvalidEvent("invalid_json_number")


def _token(value: object, code: str) -> str:
    if not isinstance(value, str) or not _TOKEN.fullmatch(value):
        raise InvalidEvent(code)
    return value


def _timestamp(value: object) -> datetime:
    if not isinstance(value, str) or not _TIMESTAMP.fullmatch(value):
        raise InvalidEvent("invalid_timestamp")
    try:
        # Reject offsets outside the ISO hour/minute ranges explicitly.
        if not value.endswith("Z") and (int(value[-5:-3]) > 23 or int(value[-2:]) > 59):
            raise ValueError
        return datetime.fromisoformat(value).astimezone(UTC)
    except (ValueError, OverflowError):
        raise InvalidEvent("invalid_timestamp") from None


def _latency(value: object) -> float | None:
    if value is None:
        return None
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise InvalidEvent("invalid_latency")
    try:
        result = float(value)
    except OverflowError:
        raise InvalidEvent("invalid_latency") from None
    if not math.isfinite(result) or not 0 <= result <= 3_600_000:
        raise InvalidEvent("invalid_latency")
    return 0.0 if result == 0 else result


def parse_line(line: str) -> LogEvent:
    """Decode one controlled JSON object. Reject unrecognized fields by design."""
    if len(line) > MAX_LINE_CHARS:
        raise InvalidEvent("line_too_long")
    try:
        decoded: object = json.loads(
            line, object_pairs_hook=_unique_object, parse_constant=_reject_constant
        )
    except InvalidEvent:
        raise
    except (ValueError, RecursionError):
        raise InvalidEvent("invalid_json") from None
    if not isinstance(decoded, dict):
        raise InvalidEvent("invalid_object")
    if not decoded.keys() >= _REQUIRED:
        raise InvalidEvent("missing_field")
    if not decoded.keys() <= _ALLOWED:
        raise InvalidEvent("unknown_field")
    source_id = _token(decoded["event_id"], "invalid_event_id")
    service = _token(decoded["service"], "invalid_service").lower()
    timestamp = _timestamp(decoded["timestamp"])
    level: object = decoded["severity"]
    if not isinstance(level, str):
        raise InvalidEvent("invalid_severity")
    try:
        normalized = level.strip().upper()
        severity = Severity("WARNING" if normalized == "WARN" else normalized)
    except ValueError:
        raise InvalidEvent("invalid_severity") from None
    message: object = decoded["message"]
    if not isinstance(message, str) or not message.strip() or len(message) > MAX_MESSAGE_CHARS:
        raise InvalidEvent("invalid_message")
    # Reject control characters and lone surrogates; line boundaries must stay intact.
    if any(ord(char) < 32 or 0xD800 <= ord(char) <= 0xDFFF for char in message):
        raise InvalidEvent("invalid_message")
    return LogEvent(
        source_id,
        timestamp,
        service,
        severity,
        redact(message.strip()),
        _latency(decoded.get("latency_ms")),
    )
