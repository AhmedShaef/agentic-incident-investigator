# Synthetic incident fixture (schema v1)

This dataset is generated locally, not collected from a production system. It contains
no real customer records, credentials or personal data. The default seed is `42`.
The generator is `incident_investigator.ingestion.generator`.

From the repository root:

```sh
uv run --locked python -m incident_investigator.ingestion.generator --output artifacts/m02 --seed 42
```

The output directory must not already exist; choose a new directory for another run.
Generated files belong under ignored `artifacts/`, not in Git. Runbook examples in
`runbooks/` are authored synthetic reference documents for the future retrieval module.

## Dataset construction

The fixture spans 60 minutes starting 2026-01-01 00:00 UTC, for gateway, payments and
database services. It has background variation in request rates, latencies and occasional
errors. Each event represents one synthetic request observation, not an actual trace.
The first 30 minutes contain only normal windows. The next 30 contain normal and injected
anomalous windows. All services in each minute stay in the same partition.

| Minutes (half-open) | Affected service | Injected scenario |
| --- | --- | --- |
| 32–36 | database | Connection pool exhaustion |
| 38–42 | payments | Memory pressure |
| 44–48 | gateway | Network latency |
| 49–53 | payments | Application exceptions |
| 54–58 | gateway | Traffic spike |

At seed 42, the generator produced 1,729 events, 90 training windows and 90 evaluation
windows (20 positive anomaly windows, 70 normal windows). This is a generation count,
not a model accuracy result. Scenarios are simplified, single-service injections; the
fixture does not establish causal diagnosis or production realism. The labels and
scenario schedule are public and therefore not a blind benchmark. M03 should not tune
thresholds using evaluation labels. Use additional independent seeds/scenarios for later
qualification, and report the selection procedure.

## Outputs

| File | Purpose |
| --- | --- |
| `synthetic.jsonl` | Generated raw synthetic inputs only |
| `evidence.jsonl` | Canonical sanitized records with stable evidence IDs |
| `train.csv` | Chronological normal training windows |
| `evaluation.csv` | Held-out feature windows |
| `evaluation_labels.csv` | Separate evaluation labels joined by window start and service |
| `manifest.json` | Provenance, seed, split boundary, counts and SHA-256 of output files |

Feature columns must be selected using `FEATURE_COLUMNS` from `ingestion.features`.
Window timestamps and service names are metadata, not numerical features. Labels and
scenario names must never be passed into the model as features. Any fitted preprocessing
(imputation/scaling, for example) must be fitted on training data only.
