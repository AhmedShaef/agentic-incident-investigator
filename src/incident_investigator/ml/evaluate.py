"""Ground-truth-only evaluation, with safe behavior for zero predicted positives."""

from dataclasses import asdict, dataclass

from incident_investigator.ml.detectors import ScoredWindow


@dataclass(frozen=True, slots=True)
class BinaryMetrics:
    true_positive: int
    false_positive: int
    true_negative: int
    false_negative: int
    precision: float
    recall: float
    f1: float
    accuracy: float
    false_positive_rate: float


def evaluate(labels: tuple[bool, ...], predictions: tuple[ScoredWindow, ...]) -> BinaryMetrics:
    if not labels or len(labels) != len(predictions):
        raise ValueError("evaluation_length_mismatch")
    tp = sum(actual and item.is_anomaly for actual, item in zip(labels, predictions, strict=True))
    fp = sum(
        not actual and item.is_anomaly for actual, item in zip(labels, predictions, strict=True)
    )
    fn = sum(
        actual and not item.is_anomaly for actual, item in zip(labels, predictions, strict=True)
    )
    tn = len(labels) - tp - fp - fn
    precision = tp / (tp + fp) if tp + fp else 0.0
    recall = tp / (tp + fn) if tp + fn else 0.0
    return BinaryMetrics(
        tp,
        fp,
        tn,
        fn,
        precision,
        recall,
        2 * precision * recall / (precision + recall) if precision + recall else 0.0,
        (tp + tn) / len(labels),
        fp / (fp + tn) if fp + tn else 0.0,
    )


def comparison(
    labels: tuple[bool, ...],
    scenarios: tuple[str, ...],
    forest: tuple[ScoredWindow, ...],
    baseline: tuple[ScoredWindow, ...],
) -> dict[str, object]:
    if not (len(labels) == len(scenarios) == len(forest) == len(baseline)):
        raise ValueError("evaluation_length_mismatch")
    grouped: dict[str, dict[str, int]] = {}
    for scenario, actual, learned, simple in zip(scenarios, labels, forest, baseline, strict=True):
        if not actual:
            continue
        item = grouped.setdefault(
            scenario,
            {"total": 0, "isolation_forest_detected": 0, "baseline_detected": 0},
        )
        item["total"] += 1
        item["isolation_forest_detected"] += int(learned.is_anomaly)
        item["baseline_detected"] += int(simple.is_anomaly)
    return {
        "isolation_forest": asdict(evaluate(labels, forest)),
        "threshold_baseline": asdict(evaluate(labels, baseline)),
        "detected_by_scenario": dict(sorted(grouped.items())),
    }
