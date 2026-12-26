"""Strict, manifest-verified M02 feature loading; labels never enter model features."""

import csv
import hashlib
import json
import math
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

from incident_investigator.ingestion.features import FEATURE_COLUMNS, FeatureWindow

_FEATURE_HEADER = ["window_start", "service", *FEATURE_COLUMNS]
_LABEL_HEADER = ["window_start", "service", "is_anomaly", "scenario"]
_ARTIFACT_NAMES = frozenset(
    {"train.csv", "evaluation.csv", "evaluation_labels.csv", "evidence.jsonl", "synthetic.jsonl"}
)


@dataclass(frozen=True, slots=True)
class Dataset:
    """Training and evaluation windows with strictly separate evaluation labels."""

    training: tuple[FeatureWindow, ...]
    evaluation: tuple[FeatureWindow, ...]
    labels: tuple[bool, ...]
    scenarios: tuple[str, ...]
    seed: int
    source_hashes: tuple[tuple[str, str], ...]


def _rows(path: Path, header: list[str]) -> list[dict[str, str]]:
    with path.open("r", encoding="utf-8", newline="") as stream:
        reader = csv.DictReader(stream, strict=True)
        if reader.fieldnames != header:
            raise ValueError("invalid_csv_columns")
        result = list(reader)
    if not result or any(
        None in row or any(value is None for value in row.values()) for row in result
    ):
        raise ValueError("invalid_csv_rows")
    return result


def _timestamp(value: str) -> datetime:
    try:
        timestamp = datetime.fromisoformat(value)
    except ValueError:
        raise ValueError("invalid_window_timestamp") from None
    if timestamp.tzinfo != UTC or timestamp.second != 0 or timestamp.microsecond != 0:
        raise ValueError("invalid_window_timestamp")
    return timestamp


def _float(value: str, *, missing: bool = False) -> float | None:
    if missing and value == "":
        return None
    try:
        result = float(value)
    except ValueError:
        raise ValueError("invalid_numeric_feature") from None
    if not math.isfinite(result):
        raise ValueError("nonfinite_feature")
    return result


def _integer(value: str) -> int:
    try:
        result = int(value)
    except ValueError:
        raise ValueError("invalid_integer_feature") from None
    return result


def _windows(path: Path) -> tuple[FeatureWindow, ...]:
    result: list[FeatureWindow] = []
    keys: set[tuple[datetime, str]] = set()
    for row in _rows(path, _FEATURE_HEADER):
        start = _timestamp(row["window_start"])
        service = row["service"]
        if (
            not service
            or len(service) > 64
            or not all(
                character.isascii() and (character.isalnum() or character in "._-")
                for character in service
            )
        ):
            raise ValueError("invalid_feature_service")
        key = (start, service)
        if key in keys:
            raise ValueError("duplicate_feature_window")
        keys.add(key)
        count = _integer(row["event_count"])
        errors = _integer(row["error_count"])
        rate = _float(row["error_rate"])
        mean = _float(row["latency_mean_ms"], missing=True)
        latency_count = _integer(row["latency_count"])
        if (
            count < 1
            or not 0 <= errors <= count
            or not 0 <= latency_count <= count
            or rate is None
            or abs(rate - errors / count) > 1e-9
            or (mean is None) != (latency_count == 0)
            or (mean is not None and not 0 <= mean <= 3_600_000)
        ):
            raise ValueError("inconsistent_features")
        result.append(FeatureWindow(start, service, count, errors, rate, mean, latency_count))
    if result != sorted(result, key=lambda window: (window.start, window.service)):
        raise ValueError("unsorted_feature_windows")
    return tuple(result)


def _labels(
    path: Path, windows: tuple[FeatureWindow, ...]
) -> tuple[tuple[bool, ...], tuple[str, ...]]:
    rows = _rows(path, _LABEL_HEADER)
    if len(rows) != len(windows):
        raise ValueError("label_count_mismatch")
    flags: list[bool] = []
    scenarios: list[str] = []
    for row, window in zip(rows, windows, strict=True):
        if (row["window_start"], row["service"]) != (window.start.isoformat(), window.service):
            raise ValueError("label_key_mismatch")
        flag = row["is_anomaly"]
        scenario = row["scenario"]
        if flag not in {"0", "1"} or not scenario or (scenario == "normal") != (flag == "0"):
            raise ValueError("invalid_evaluation_label")
        flags.append(flag == "1")
        scenarios.append(scenario)
    return tuple(flags), tuple(scenarios)


def load_dataset(directory: Path) -> Dataset:
    """Verify artifact hashes and strict feature/label separation before evaluation."""
    manifest = json.loads((directory / "manifest.json").read_text(encoding="utf-8"))
    if not isinstance(manifest, dict) or manifest.get("schema_version") != 1:
        raise ValueError("unsupported_manifest")
    hashes = manifest.get("sha256")
    if not isinstance(hashes, dict) or hashes.keys() != _ARTIFACT_NAMES:
        raise ValueError("manifest_artifact_set_mismatch")
    for name in sorted(_ARTIFACT_NAMES):
        if not isinstance(hashes[name], str):
            raise ValueError("invalid_manifest_hash")
        if hashlib.sha256((directory / name).read_bytes()).hexdigest() != hashes[name]:
            raise ValueError("artifact_hash_mismatch")
    training = _windows(directory / "train.csv")
    evaluation = _windows(directory / "evaluation.csv")
    if max(item.start for item in training) >= min(item.start for item in evaluation):
        raise ValueError("training_evaluation_overlap")
    cutoff = _timestamp(str(manifest["cutoff_utc"]))
    if any(window.start >= cutoff for window in training) or any(
        window.start < cutoff for window in evaluation
    ):
        raise ValueError("cutoff_mismatch")
    if (
        len(training) != manifest["train_windows"]
        or len(evaluation) != manifest["evaluation_windows"]
    ):
        raise ValueError("window_count_mismatch")
    labels, scenarios = _labels(directory / "evaluation_labels.csv", evaluation)
    if sum(labels) != manifest["evaluation_anomaly_windows"]:
        raise ValueError("label_manifest_mismatch")
    seed = manifest["seed"]
    if type(seed) is not int:
        raise ValueError("invalid_dataset_seed")
    return Dataset(training, evaluation, labels, scenarios, seed, tuple(sorted(hashes.items())))
