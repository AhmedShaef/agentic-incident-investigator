import csv
import hashlib
import json
from datetime import UTC, datetime
from pathlib import Path

import pytest

from incident_investigator.ingestion.features import chronological_split, extract_windows
from incident_investigator.ingestion.generator import CUTOFF, generate_lines, write_dataset
from incident_investigator.ingestion.pipeline import canonical_event, ingest


def event(event_id: str, timestamp: str, severity: str, latency: float | None) -> str:
    return json.dumps(
        {
            "event_id": event_id,
            "timestamp": timestamp,
            "service": "payments",
            "severity": severity,
            "message": "request",
            "latency_ms": latency,
        }
    )


def test_window_math_and_missing_values() -> None:
    result = ingest(
        [
            event("a", "2026-01-01T00:00:00Z", "INFO", 20),
            event("b", "2026-01-01T00:00:59Z", "ERROR", 40),
            event("c", "2026-01-01T00:00:30Z", "CRITICAL", None),
            event("d", "2026-01-01T00:01:00Z", "INFO", None),
        ]
    )
    first, second = extract_windows(result.evidence)
    assert first.vector() == (3, 2, 2 / 3, 30.0, 2)
    assert second.vector() == (1, 0, 0.0, None, 0)
    assert first.start < second.start
    assert first.start.tzinfo == UTC
    with pytest.raises(ValueError, match="duplicate_evidence"):
        extract_windows(result.evidence * 2)


def test_seed_and_split() -> None:
    raw = generate_lines(42)
    assert raw == generate_lines(42)
    assert raw != generate_lines(43)
    result = ingest(raw)
    assert not result.issues and result.duplicates == 0
    windows = extract_windows(result.evidence)
    train, evaluation = chronological_split(windows, CUTOFF)
    assert len(train) == len(evaluation) == 90
    assert max(w.start for w in train) < min(w.start for w in evaluation)
    assert all(w.start < CUTOFF for w in train)
    assert all(w.start >= CUTOFF for w in evaluation)
    with pytest.raises(ValueError, match="cutoff_requires_timezone"):
        chronological_split(windows, datetime(2026, 1, 1))
    with pytest.raises(ValueError, match="cutoff_must_align_to_minute"):
        chronological_split(windows, CUTOFF.replace(second=1))
    with pytest.raises(ValueError, match="empty_split"):
        chronological_split(windows, datetime(2025, 1, 1, tzinfo=UTC))


def test_dataset_artifacts(tmp_path: Path) -> None:
    first, second = tmp_path / "first", tmp_path / "second"
    manifest = write_dataset(first, 42)
    assert manifest == write_dataset(second, 42)
    for path in first.iterdir():
        assert path.read_bytes() == (second / path.name).read_bytes()
    assert manifest["train_windows"] == manifest["evaluation_windows"] == 90
    assert manifest["evaluation_anomaly_windows"] == 20
    recorded = json.loads((first / "manifest.json").read_text(encoding="utf-8"))
    for name, digest in recorded["sha256"].items():
        assert hashlib.sha256((first / name).read_bytes()).hexdigest() == digest
    with (first / "evaluation.csv").open(encoding="utf-8", newline="") as stream:
        features = list(csv.DictReader(stream))
    with (first / "evaluation_labels.csv").open(encoding="utf-8", newline="") as stream:
        labels = list(csv.DictReader(stream))
    assert "scenario" not in features[0] and "is_anomaly" not in features[0]
    assert [(r["window_start"], r["service"]) for r in features] == [
        (r["window_start"], r["service"]) for r in labels
    ]
    assert sum(int(r["is_anomaly"]) for r in labels) == 20
    with pytest.raises(FileExistsError):
        write_dataset(first, 42)


def test_exported_evidence_resolves(tmp_path: Path) -> None:
    output = tmp_path / "dataset"
    write_dataset(output, 42)
    result = ingest(generate_lines(42))
    exported = {
        row["evidence_id"]: row["event"]
        for row in map(
            json.loads, (output / "evidence.jsonl").read_text(encoding="utf-8").splitlines()
        )
    }

    assert len(exported) == len(result.evidence)
    for item in result.evidence:
        assert exported[item.evidence_id] == json.loads(canonical_event(item.event))
