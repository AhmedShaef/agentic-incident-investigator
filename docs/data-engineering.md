# M02: Data ingestion and preparation

Implementation scope: controlled JSONL input, canonical evidence, synthetic fixture,
per-service window features and chronological splitting. No model is trained in M02.
No additional runtime dependencies are needed.

## Data contract

Input is an iterable of decoded UTF-8 JSONL lines. Each line contains exactly one object:

```json
{"event_id":"evt-001","timestamp":"2026-01-01T03:00:00+03:00","service":"PAYMENTS","severity":"warn","message":"request completed","latency_ms":42}
```

Required fields: `event_id`, `timestamp`, `service`, `severity`, `message`.
`latency_ms` is optional and may be null; finite numeric values from 0 through 3,600,000
are permitted. Booleans are not numbers. IDs and service names are opaque synthetic tokens
(1–64 ASCII characters, starting with an alphanumeric). Service names are lowercased.
Timestamps require seconds and an explicit offset or Z; convert to UTC. Severity is
normalized to DEBUG, INFO, WARNING, ERROR or CRITICAL (`WARN` is an alias).
Unknown fields, duplicate JSON keys, oversized messages/lines, invalid times and malformed
records are rejected. Input must be predecoded; callers handle file/encoding/I/O errors.

## Pipeline

1. Decode and validate, using fixed error codes instead of returning raw input in diagnostics.
2. Normalize timestamps, severity and service names, and redact supported message patterns.
3. Serialize canonical sanitized records as sorted-key JSON. Compute an `ev-` prefixed SHA-256
   over those bytes. Evidence IDs identify sanitized content and are not authentication tokens.
4. Deduplicate repeated source IDs with identical normalized evidence. Reject conflicting
   content with the same source ID and retain the first valid record; investigate conflicts
   before treating a batch as authoritative. Output is ordered by UTC time and evidence ID.
5. Aggregate observed one-minute UTC windows by service. Empty windows are not fabricated.
6. Partition windows at an aligned cutoff; all services in the same minute stay together.

`IngestionResult.evidence` retains each ID with its sanitized record; the JSONL export retains
this association so citations can be resolved. The original raw input is not retained by
`ingest`. The generator writes raw input only because its own input is synthetic.

### Privacy boundaries

The message redactor covers common named credential assignments, Basic/Bearer authorization
values, email addresses and URL user/password patterns. This is best-effort pattern matching,
not a complete data-loss prevention system. It does not guarantee detection of arbitrary tokens,
encoded secrets, personal names, phone numbers or credentials hidden in identifiers. Use only
controlled, already-authorized and sanitized input; do not send production logs to this MVP.
No raw parse errors or rejected records are emitted by the ingestion API. The batch is in-memory
and has per-line limits, not a production-grade streaming storage or total resource quota.

## Window features

| Feature | Definition |
| --- | --- |
| event_count | Observed records per minute (request count only in the synthetic fixture) |
| error_count | ERROR or CRITICAL records |
| error_rate | error_count / event_count |
| latency_mean_ms | Mean of non-null latency observations; null if none |
| latency_count | Number of latency observations |

Window interval is `[start, start + 60 seconds)`. For general logs, event count is not
necessarily request throughput. Missing latency remains missing instead of being silently
replaced with zero. No label, incident name, timestamp or service token is included in
`FeatureWindow.vector()`. The synthetic generator produces labels separately for later
scoring. Any trainable preprocessing belongs to M03 and must use training data only.

## Verification

Run the complete quality gate:

```sh
uv run --locked python scripts/check.py
```

Generate the controlled fixture using the command in [datasets/README.md](../datasets/README.md).
Tests verify normalization, malformed records, redaction, deterministic evidence identity,
conflicts, window math, missing latency, chronology, labels, SHA-256 and reproducibility.
