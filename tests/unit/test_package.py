from importlib.metadata import version

import incident_investigator


def test_package_import() -> None:
    assert incident_investigator.__name__ == "incident_investigator"


def test_package_metadata() -> None:
    assert version("agentic-incident-investigator")
