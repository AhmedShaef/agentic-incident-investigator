"""Reproducible M03 training and held-out evaluation command."""

import argparse
import hashlib
import json
import platform
from pathlib import Path

import joblib  # type: ignore[import-untyped]
import numpy
import sklearn  # type: ignore[import-untyped]

from incident_investigator.ml.dataset import load_dataset
from incident_investigator.ml.detectors import fit, score
from incident_investigator.ml.evaluate import comparison


def train_and_evaluate(
    data: Path, output: Path, *, seed: int = 42, trees: int = 128
) -> dict[str, object]:
    """Create an auditable model and metrics in a NEW output directory."""
    dataset = load_dataset(data)
    model = fit(dataset.training, seed=seed, n_estimators=trees)
    evaluation = dataset.evaluation
    forest = score(model, evaluation)
    baseline = score(model, evaluation, baseline=True)
    metrics = comparison(dataset.labels, dataset.scenarios, forest, baseline)
    output.mkdir(parents=True, exist_ok=False)
    model_path = output / "isolation_forest.joblib"
    # Security: load only files you created and control; joblib uses unsafe pickle semantics.
    joblib.dump(model, model_path, compress=3)
    result: dict[str, object] = {
        "schema_version": 1,
        "provenance": "synthetic / public scenarios; not a blind benchmark",
        "random_seed": seed,
        "dataset_seed": dataset.seed,
        "trees": trees,
        "training_windows": len(dataset.training),
        "evaluation_windows": len(dataset.evaluation),
        "dataset_sha256": dict(dataset.source_hashes),
        "versions": {
            "python": platform.python_version(),
            "numpy": numpy.__version__,
            "scikit_learn": sklearn.__version__,
            "joblib": joblib.__version__,
        },
        "models": metrics,
        "services": {
            service: {
                "training_windows": detector.training_count,
                "isolation_forest_training_cutoff": detector.forest_cutoff,
                "training_medians": detector.medians.tolist(),
                "threshold_baseline_limits": detector.baseline_limits.tolist(),
            }
            for service, detector in sorted(model.services.items())
        },
        "model_sha256": hashlib.sha256(model_path.read_bytes()).hexdigest(),
        "limitations": [
            "Evaluation incidents and scenario schedule are public synthetic fixtures.",
            "No tuning used evaluation labels; thresholds calibrated on training data only.",
            "Anomaly scores and unusual features do not establish root causes.",
            "Joblib files can execute code on load: never load untrusted model artifacts.",
            "Small 30-window service training sets; results do not generalize to production.",
        ],
    }
    (output / "metrics.json").write_text(
        json.dumps(result, sort_keys=True, indent=2) + "\n", encoding="utf-8", newline="\n"
    )
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--trees", type=int, default=128)
    args = parser.parse_args()
    print(
        json.dumps(
            train_and_evaluate(args.data, args.output, seed=args.seed, trees=args.trees),
            indent=2,
            sort_keys=True,
        )
    )


if __name__ == "__main__":
    main()
