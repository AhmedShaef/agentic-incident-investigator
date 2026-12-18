"""Best-effort redaction of supported sensitive text patterns."""

import re

# Redact the whole matched assignment/header rather than retaining the value.
_ASSIGNMENT = re.compile(
    r"(?i)\b(?:password|passwd|pwd|secret|api[_-]?key|access[_-]?token|"
    r"refresh[_-]?token|token)\b[\"']?\s*[:=]\s*"
    r"(?:\"[^\"\r\n]*\"|'[^'\r\n]*'|[^\s,;}\]\"']+)"
)
_AUTH = re.compile(r"(?i)\b(?:bearer|basic)\s+[A-Za-z0-9._~+/=-]+")
_EMAIL = re.compile(r"(?i)\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}\b")
_URL_CREDENTIALS = re.compile(r"(?i)\b[a-z][a-z0-9+.-]*://[^\s/@]+:[^\s/@]+@")


def redact(message: str) -> str:
    """Remove supported secrets and email patterns; not a general DLP engine."""
    for pattern in (_URL_CREDENTIALS, _AUTH, _ASSIGNMENT, _EMAIL):
        message = pattern.sub("[REDACTED]", message)
    return message
