"""Reproducible synthetic incident fixture and preparation command."""

import argparse
import csv
import hashlib
import json
import random
from datetime import UTC, datetime, timedelta
from pathlib import Path

from incident_investigator.ingestion.features import (
    FEATURE_COLUMNS,
    FeatureWindow,
    chronological_split,
    extract_windows,
)
from incident_investigator.ingestion.pipeline import canonical_event, ingest

START = datetime(2026, 1, 1, tzinfo=UTC)
CUTOFF = START + timedelta(minutes=30)
SERVICES = ("gateway", "payments", "database")
# Half-open intervals; each scenario affects one service. Labels are never ingested.
SCENARIOS = (
    (32, 36, "database", "connection_pool"),
    (38, 42, "payments", "memory_pressure"),
    (44, 48, "gateway", "network_latency"),
    (49, 53, "payments", "application_exception"),
    (54, 58, "gateway", "traffic_spike"),
)


def scenario_at(minute: int, service: str) -> str:
    for begin, end, target, scenario in SCENARIOS:
        if begin <= minute < end and service == target:
            return scenario
    return "normal"


def generate_lines(seed: int) -> tuple[str, ...]:
    rng = random.Random(seed)
    lines: list[str] = []
    baseline = {"gateway": 35, "payments": 75, "database": 20}
    for minute in range(60):
        for service in SERVICES:
            scenario = scenario_at(minute, service)
            count = rng.randint(7, 11) if scenario != "traffic_spike" else rng.randint(30, 42)
            for index in range(count):
                latency = float(baseline[service] + rng.randint(-10, 15))
                severity = "INFO"
                message = "request completed"
                if rng.random() < 0.03:
                    severity, message = "ERROR", "transient request failure"
                if scenario == "connection_pool":
                    latency += rng.randint(200, 1000)
                    if rng.random() < 0.75:
                        severity, message = "ERROR", "connection acquisition timed out"
                elif scenario == "memory_pressure":
                    latency += rng.randint(70, 500)
                    if rng.random() < 0.45:
                        severity, message = "ERROR", "allocation failed"
                elif scenario == "network_latency":
                    latency += rng.randint(400, 1800)
                    if rng.random() < 0.25:
                        severity, message = "ERROR", "upstream response deadline exceeded"
                elif scenario == "application_exception" and rng.random() < 0.8:
                    severity, message = "ERROR", "request handler raised an exception"
                elif scenario == "traffic_spike":
                    latency += rng.randint(10, 70)
                time = START + timedelta(minutes=minute, seconds=index)
                lines.append(
                    json.dumps(
                        {
                            "event_id": f"evt-{minute:02d}-{service}-{index:02d}",
                            "timestamp": time.isoformat(),
                            "service": service,
                            "severity": severity,
                            "message": message,
                            "latency_ms": latency,
                        },
                        sort_keys=True,
                        separators=(",", ":"),
                    )
                )
    return tuple(lines)


def _write_lines(path: Path, lines: tuple[str, ...]) -> None:
    path.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")


def _write_features(path: Path, windows: tuple[FeatureWindow, ...]) -> None:
    with path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.writer(stream, lineterminator="\n")
        writer.writerow(("window_start", "service", *FEATURE_COLUMNS))
        for window in windows:
            writer.writerow((window.start.isoformat(), window.service, *window.vector()))


def write_dataset(output: Path, seed: int) -> dict[str, object]:
    """Write only to a new directory; no existing evaluation data is overwritten."""
    raw = generate_lines(seed)
    result = ingest(raw)
    if result.issues or result.duplicates or len(result.evidence) != len(raw):
        raise RuntimeError("synthetic_fixture_failed_validation")
    windows = extract_windows(result.evidence)
    train, evaluation = chronological_split(windows, CUTOFF)
    output.mkdir(parents=True, exist_ok=False)
    _write_lines(output / "synthetic.jsonl", raw)
    _write_lines(
        output / "evidence.jsonl",
        tuple(
            json.dumps(
                {"evidence_id": item.evidence_id, "event": json.loads(canonical_event(item.event))},
                sort_keys=True,
                separators=(",", ":"),
            )
            for item in result.evidence
        ),
    )
    _write_features(output / "train.csv", train)
    _write_features(output / "evaluation.csv", evaluation)
    with (output / "evaluation_labels.csv").open("w", encoding="utf-8", newline="") as stream:
        writer = csv.writer(stream, lineterminator="\n")
        writer.writerow(("window_start", "service", "is_anomaly", "scenario"))
        for window in evaluation:
            minute = int((window.start - START).total_seconds() // 60)
            scenario = scenario_at(minute, window.service)
            writer.writerow(
                (window.start.isoformat(), window.service, int(scenario != "normal"), scenario)
            )
    hashes = {
        path.name: hashlib.sha256(path.read_bytes()).hexdigest()
        for path in sorted(output.iterdir())
    }
    manifest: dict[str, object] = {
        "schema_version": 1,
        "provenance": "synthetic; no production or personal data",
        "seed": seed,
        "cutoff_utc": CUTOFF.isoformat(),
        "window_seconds": 60,
        "event_count": len(result.evidence),
        "train_windows": len(train),
        "evaluation_windows": len(evaluation),
        "evaluation_anomaly_windows": sum(
            scenario_at(int((w.start - START).total_seconds() // 60), w.service) != "normal"
            for w in evaluation
        ),
        "sha256": hashes,
    }
    (output / "manifest.json").write_text(
        json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8", newline="\n"
    )
    return manifest


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()
    print(json.dumps(write_dataset(args.output, args.seed), indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
