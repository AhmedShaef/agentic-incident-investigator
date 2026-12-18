"""Fixed one-minute UTC windows and leakage-resistant chronological splitting."""

from collections import defaultdict
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import UTC, datetime
from statistics import fmean

from incident_investigator.core.models import Evidence, Severity

FEATURE_COLUMNS = ("event_count", "error_count", "error_rate", "latency_mean_ms", "latency_count")


@dataclass(frozen=True, slots=True)
class FeatureWindow:
    start: datetime
    service: str
    event_count: int
    error_count: int
    error_rate: float
    latency_mean_ms: float | None
    latency_count: int

    def vector(self) -> tuple[float | int | None, ...]:
        """Only numerical features, never scenario labels, timestamps or service names."""
        return (
            self.event_count,
            self.error_count,
            self.error_rate,
            self.latency_mean_ms,
            self.latency_count,
        )


def extract_windows(evidence: Iterable[Evidence]) -> tuple[FeatureWindow, ...]:
    """Aggregate observed event windows; absent windows are not synthetic zeroes."""
    groups: dict[tuple[datetime, str], list[Evidence]] = defaultdict(list)
    seen: set[str] = set()
    for item in evidence:
        if item.evidence_id in seen:
            raise ValueError("duplicate_evidence")
        seen.add(item.evidence_id)
        start = item.event.timestamp.astimezone(UTC).replace(second=0, microsecond=0)
        groups[start, item.event.service].append(item)
    result: list[FeatureWindow] = []
    for (start, service), items in sorted(groups.items()):
        count = len(items)
        errors = sum(item.event.severity in (Severity.ERROR, Severity.CRITICAL) for item in items)
        latencies = [item.event.latency_ms for item in items if item.event.latency_ms is not None]
        result.append(
            FeatureWindow(
                start,
                service,
                count,
                errors,
                errors / count,
                fmean(latencies) if latencies else None,
                len(latencies),
            )
        )
    return tuple(result)


def chronological_split(
    windows: Iterable[FeatureWindow], cutoff: datetime
) -> tuple[tuple[FeatureWindow, ...], tuple[FeatureWindow, ...]]:
    """All services in a minute stay together. Cutoff is an aligned UTC instant."""
    if cutoff.tzinfo is None or cutoff.utcoffset() is None:
        raise ValueError("cutoff_requires_timezone")
    cutoff = cutoff.astimezone(UTC)
    if cutoff.second or cutoff.microsecond:
        raise ValueError("cutoff_must_align_to_minute")
    ordered = sorted(windows, key=lambda item: (item.start, item.service))
    train = tuple(item for item in ordered if item.start < cutoff)
    evaluation = tuple(item for item in ordered if item.start >= cutoff)
    if not train or not evaluation:
        raise ValueError("empty_split")
    return train, evaluation
