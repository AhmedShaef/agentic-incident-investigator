import pytest

from incident_investigator.core.config import Settings


def test_default_settings() -> None:
    settings = Settings.from_env({})
    assert settings.ollama_base_url == "http://127.0.0.1:11434"
    assert settings.ollama_model is None
    assert settings.max_steps == 12
    assert settings.timeout_seconds == 120


def test_explicit_settings() -> None:
    settings = Settings.from_env(
        {
            "AII_OLLAMA_BASE_URL": "http://localhost:11434/",
            "AII_OLLAMA_MODEL": "example-model",
            "AII_MAX_STEPS": "8",
            "AII_TIMEOUT_SECONDS": "60",
        }
    )
    assert settings.ollama_base_url == "http://localhost:11434"
    assert settings.ollama_model == "example-model"
    assert settings.max_steps == 8
    assert settings.timeout_seconds == 60


@pytest.mark.parametrize(
    ("name", "value"),
    [
        ("AII_OLLAMA_BASE_URL", "ftp://localhost"),
        ("AII_OLLAMA_BASE_URL", "http://"),
        ("AII_OLLAMA_BASE_URL", "http://user:secret@localhost"),
        ("AII_OLLAMA_BASE_URL", "http://localhost:99999"),
        ("AII_OLLAMA_BASE_URL", "http://localhost/api"),
        ("AII_MAX_STEPS", "0"),
        ("AII_MAX_STEPS", "101"),
        ("AII_MAX_STEPS", "abc"),
        ("AII_TIMEOUT_SECONDS", "0"),
        ("AII_TIMEOUT_SECONDS", "601"),
    ],
)
def test_invalid_settings(name: str, value: str) -> None:
    with pytest.raises(ValueError, match=name):
        Settings.from_env({name: value})


def test_process_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    for name in (
        "AII_OLLAMA_BASE_URL",
        "AII_OLLAMA_MODEL",
        "AII_MAX_STEPS",
        "AII_TIMEOUT_SECONDS",
    ):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("AII_MAX_STEPS", "4")
    assert Settings.from_env().max_steps == 4
