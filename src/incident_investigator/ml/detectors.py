"""Training-only calibration of service-specific baseline and Isolation Forest detectors."""

from collections import defaultdict
from dataclasses import dataclass
from datetime import datetime

import numpy as np
from numpy.typing import NDArray
from sklearn.ensemble import IsolationForest  # type: ignore[import-untyped]

from incident_investigator.ingestion.features import FEATURE_COLUMNS, FeatureWindow


@dataclass(frozen=True, slots=True)
class ScoredWindow:
    """An anomaly score is not an explanation or proof of root cause."""

    start: datetime
    service: str
    score: float
    is_anomaly: bool
    feature_context: tuple[tuple[str, float | None, float], ...]


@dataclass(slots=True)
class ServiceDetector:
    forest: IsolationForest
    medians: NDArray[np.float64]
    forest_cutoff: float
    baseline_limits: NDArray[np.float64]
    training_count: int


@dataclass(slots=True)
class DetectorBundle:
    services: dict[str, ServiceDetector]
    seed: int
    n_estimators: int


def _matrix(windows: tuple[FeatureWindow, ...]) -> NDArray[np.float64]:
    if not windows:
        raise ValueError("empty_feature_batch")
    rows = [
        tuple(np.nan if value is None else float(value) for value in item.vector())
        for item in windows
    ]
    matrix = np.asarray(rows, dtype=np.float64)
    if (
        matrix.shape != (len(windows), len(FEATURE_COLUMNS))
        or not np.isfinite(matrix[~np.isnan(matrix)]).all()
    ):
        raise ValueError("invalid_feature_matrix")
    return matrix


def _fill(matrix: np.ndarray, medians: NDArray[np.float64]) -> np.ndarray:
    return np.where(np.isnan(matrix), medians, matrix)


def fit(
    training: tuple[FeatureWindow, ...], *, seed: int = 42, n_estimators: int = 128
) -> DetectorBundle:
    """Fit exclusively on supplied normal training windows; never consumes eval labels."""
    if n_estimators < 16 or n_estimators > 1024:
        raise ValueError("invalid_tree_count")
    grouped: dict[str, list[FeatureWindow]] = defaultdict(list)
    for window in training:
        grouped[window.service].append(window)
    if not grouped or any(len(windows) < 8 for windows in grouped.values()):
        raise ValueError("insufficient_training_windows")
    services: dict[str, ServiceDetector] = {}
    for index, service in enumerate(sorted(grouped)):
        rows = tuple(grouped[service])
        original = _matrix(rows)
        median_values: list[float] = []
        for feature in original.T:
            valid = feature[~np.isnan(feature)]
            median_values.append(float(np.median(valid)) if len(valid) else 0.0)
        medians = np.asarray(median_values, dtype=np.float64)
        prepared = _fill(original, medians)
        forest = IsolationForest(
            n_estimators=n_estimators,
            max_samples=min(256, len(rows)),
            contamination="auto",
            random_state=seed + index,
            n_jobs=1,
        )
        forest.fit(prepared)
        # High score means unusual; threshold calibrated on training data only.
        anomaly_scores = -forest.score_samples(prepared)
        cutoff = float(np.quantile(anomaly_scores, 0.975))
        # Simple per-service upper-envelope baseline with no evaluation-label tuning.
        peak = np.max(prepared, axis=0)
        limits = peak + np.maximum(0.05 * np.maximum(peak, 1.0), 0.1)
        services[service] = ServiceDetector(forest, medians, cutoff, limits, len(rows))
    return DetectorBundle(services, seed, n_estimators)


def _context(
    window: FeatureWindow, detector: ServiceDetector
) -> tuple[tuple[str, float | None, float], ...]:
    return tuple(
        (feature, float(value) if value is not None else None, float(median))
        for feature, value, median in zip(
            FEATURE_COLUMNS, window.vector(), detector.medians, strict=True
        )
    )


def score(
    bundle: DetectorBundle, windows: tuple[FeatureWindow, ...], *, baseline: bool = False
) -> tuple[ScoredWindow, ...]:
    """Score unseen windows, rejecting unknown services instead of guessing."""
    if not windows:
        return ()
    predictions: list[ScoredWindow | None] = [None] * len(windows)
    positions: dict[str, list[int]] = defaultdict(list)
    for position, window in enumerate(windows):
        if window.service not in bundle.services:
            raise ValueError("unknown_service")
        positions[window.service].append(position)
    for service, indices in sorted(positions.items()):
        model = bundle.services[service]
        group = tuple(windows[index] for index in indices)
        matrix = _fill(_matrix(group), model.medians)
        if baseline:
            # Maximum excess (relative to trained limit) across numerical features.
            margins = (matrix - model.baseline_limits) / np.maximum(model.baseline_limits, 1.0)
            raw_scores = np.max(margins, axis=1)
            flags = raw_scores > 0.0
        else:
            raw_scores = -model.forest.score_samples(matrix)
            flags = raw_scores > model.forest_cutoff
        for index, window, raw_score, flagged in zip(
            indices, group, raw_scores, flags, strict=True
        ):
            predictions[index] = ScoredWindow(
                window.start,
                window.service,
                float(raw_score),
                bool(flagged),
                _context(window, model),
            )
    if any(prediction is None for prediction in predictions):
        raise AssertionError("missing_prediction")
    return tuple(prediction for prediction in predictions if prediction is not None)
