"""Validated environment configuration with no import-time side effects."""

import os
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Self
from urllib.parse import urlsplit


def _bounded_int(value: str, name: str, maximum: int) -> int:
    try:
        result = int(value)
    except ValueError as exc:
        raise ValueError(f"{name} must be an integer") from exc
    if not 1 <= result <= maximum:
        raise ValueError(f"{name} must be between 1 and {maximum}")
    return result


def _base_url(value: str) -> str:
    url = value.strip()
    try:
        parsed = urlsplit(url)
        port = parsed.port
    except ValueError as exc:
        raise ValueError("AII_OLLAMA_BASE_URL must be a valid HTTP(S) origin") from exc
    if (
        parsed.scheme not in {"http", "https"}
        or not parsed.hostname
        or parsed.username is not None
        or parsed.password is not None
        or parsed.path not in {"", "/"}
        or parsed.query
        or parsed.fragment
        or (port is not None and port == 0)
        or any(char.isspace() for char in url)
    ):
        raise ValueError("AII_OLLAMA_BASE_URL must be a valid HTTP(S) origin")
    return url.rstrip("/")


@dataclass(frozen=True, slots=True)
class Settings:
    """Explicit settings for the investigation runtime."""

    ollama_base_url: str
    ollama_model: str | None
    max_steps: int
    timeout_seconds: int

    @classmethod
    def from_env(cls, env: Mapping[str, str] | None = None) -> Self:
        values = os.environ if env is None else env
        return cls(
            ollama_base_url=_base_url(values.get("AII_OLLAMA_BASE_URL", "http://127.0.0.1:11434")),
            ollama_model=values.get("AII_OLLAMA_MODEL", "").strip() or None,
            max_steps=_bounded_int(values.get("AII_MAX_STEPS", "12"), "AII_MAX_STEPS", 100),
            timeout_seconds=_bounded_int(
                values.get("AII_TIMEOUT_SECONDS", "120"), "AII_TIMEOUT_SECONDS", 600
            ),
        )
