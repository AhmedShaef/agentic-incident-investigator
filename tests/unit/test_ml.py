"""M03 regression and adversarial tests, entirely offline and deterministic."""

import csv
import hashlib
import json
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import cast

import joblib  # type: ignore[import-untyped]
import pytest

from incident_investigator.ingestion.features import FeatureWindow
from incident_investigator.ingestion.generator import write_dataset
from incident_investigator.ml.cli import train_and_evaluate
from incident_investigator.ml.dataset import load_dataset
from incident_investigator.ml.detectors import fit, score
from incident_investigator.ml.evaluate import comparison, evaluate


@pytest.fixture(scope="module")
def dataset_dir(tmp_path_factory: pytest.TempPathFactory) -> Path:
    target = tmp_path_factory.mktemp("m03") / "data"
    write_dataset(target, 42)
    return target


def test_manifest_and_label_alignment(dataset_dir: Path) -> None:
    data = load_dataset(dataset_dir)
    assert len(data.training) == len(data.evaluation) == 90
    assert sum(data.labels) == 20
    assert data.seed == 42
    assert all(item.start < data.evaluation[0].start for item in data.training)
    assert all(item.service in {"database", "gateway", "payments"} for item in data.training)


def test_detector_scores_are_deterministic(dataset_dir: Path) -> None:
    data = load_dataset(dataset_dir)
    first = fit(data.training, seed=42, n_estimators=32)
    second = fit(data.training, seed=42, n_estimators=32)
    predictions = score(first, data.evaluation)
    assert predictions == score(second, data.evaluation)
    assert len(predictions) == 90
    assert all(item.feature_context and isinstance(item.score, float) for item in predictions)
    assert len(score(first, data.evaluation, baseline=True)) == 90
    assert len(first.services) == 3


def test_held_out_labels_cannot_change_trained_detector(dataset_dir: Path) -> None:
    dataset = load_dataset(dataset_dir)
    original = fit(dataset.training, seed=9, n_estimators=24)
    assert score(original, dataset.evaluation) == score(
        fit(dataset.training, seed=9, n_estimators=24), dataset.evaluation
    )
    # The training interface accepts FeatureWindow records, not ground-truth labels.
    assert all(isinstance(window, FeatureWindow) for window in dataset.training)


def test_missing_latency_and_unknown_service(dataset_dir: Path) -> None:
    dataset = load_dataset(dataset_dir)
    detector = fit(dataset.training, n_estimators=24)
    without_latency = replace(dataset.evaluation[0], latency_mean_ms=None, latency_count=0)
    assert len(score(detector, (without_latency,))) == 1
    with pytest.raises(ValueError, match="unknown_service"):
        score(detector, (replace(dataset.evaluation[0], service="unknown"),))
    assert score(detector, ()) == ()


def test_missing_all_latency_in_training() -> None:
    start = datetime(2026, 1, 1, tzinfo=UTC)
    rows = tuple(
        FeatureWindow(start + timedelta(minutes=i), "sample", 8 + i, 0, 0.0, None, 0)
        for i in range(8)
    )
    model = fit(rows, n_estimators=16)
    assert model.services["sample"].medians[3] == 0
    assert len(score(model, rows)) == 8


def test_fails_with_insufficient_training_or_invalid_tree_count(dataset_dir: Path) -> None:
    training = load_dataset(dataset_dir).training
    with pytest.raises(ValueError, match="insufficient_training_windows"):
        fit(training[:2])
    with pytest.raises(ValueError, match="invalid_tree_count"):
        fit(training, n_estimators=5)


def test_metrics_zero_predicted_anomalies(dataset_dir: Path) -> None:
    data = load_dataset(dataset_dir)
    baseline_model = fit(data.training, n_estimators=16)
    actual = score(baseline_model, data.evaluation)
    never = tuple(replace(item, is_anomaly=False) for item in actual)
    metrics = evaluate(data.labels, never)
    assert metrics.precision == metrics.recall == metrics.f1 == 0
    assert metrics.false_negative == 20
    assert metrics.true_negative == 70
    both = comparison(data.labels, data.scenarios, never, never)
    assert cast(dict[str, object], both["threshold_baseline"])["true_positive"] == 0
    with pytest.raises(ValueError, match="evaluation_length_mismatch"):
        evaluate(data.labels[:-1], never)


def test_artifact_corruption_rejected(dataset_dir: Path, tmp_path: Path) -> None:
    target = tmp_path / "corrupt"
    target.mkdir()
    for path in dataset_dir.iterdir():
        (target / path.name).write_bytes(path.read_bytes())
    with (target / "evaluation.csv").open("a", encoding="utf-8") as stream:
        stream.write("\n")
    with pytest.raises(ValueError, match="artifact_hash_mismatch"):
        load_dataset(target)


def test_misaligned_labels_rejected(dataset_dir: Path, tmp_path: Path) -> None:
    target = tmp_path / "misaligned"
    target.mkdir()
    for path in dataset_dir.iterdir():
        (target / path.name).write_bytes(path.read_bytes())
    path = target / "evaluation_labels.csv"
    rows = list(csv.reader(path.read_text(encoding="utf-8").splitlines()))
    rows[1][1] = "other-service"
    with path.open("w", encoding="utf-8", newline="") as stream:
        csv.writer(stream, lineterminator="\n").writerows(rows)
    manifest = json.loads((target / "manifest.json").read_text(encoding="utf-8"))
    manifest["sha256"][path.name] = hashlib.sha256(path.read_bytes()).hexdigest()
    (target / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
    with pytest.raises(ValueError, match="label_key_mismatch"):
        load_dataset(target)


def test_cli_outputs_and_trusted_local_model_reload(dataset_dir: Path, tmp_path: Path) -> None:
    output = tmp_path / "trained"
    result = train_and_evaluate(dataset_dir, output, seed=42, trees=24)
    assert result["training_windows"] == result["evaluation_windows"] == 90
    assert (
        result["model_sha256"]
        == hashlib.sha256((output / "isolation_forest.joblib").read_bytes()).hexdigest()
    )
    saved = json.loads((output / "metrics.json").read_text(encoding="utf-8"))
    assert saved == result
    # This artifact was created by this very test, never obtained from an untrusted source.
    reloaded = joblib.load(output / "isolation_forest.joblib")
    dataset = load_dataset(dataset_dir)
    assert score(reloaded, dataset.evaluation) == score(
        fit(dataset.training, seed=42, n_estimators=24), dataset.evaluation
    )
    with pytest.raises(FileExistsError):
        train_and_evaluate(dataset_dir, output, trees=24)
