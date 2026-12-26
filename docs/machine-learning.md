# M03: Service-aware anomaly detection

Status: implemented candidate; qualification requires full local Python 3.12 quality gate.

## Contract

`ml.dataset.load_dataset` verifies M02 SHA-256 hashes for all five artifacts and strict
CSV headers, aligned labels, UTC window chronology, feature consistency, and source
manifest counts. Evaluation labels are held separate from `FeatureWindow` and **never
used for fitting, preprocessing or threshold selection**. Inputs must be generated
using the M02 command, not imported from unsanitized production logs.

`ml.detectors.fit` trains one Isolation Forest for each service, since services have
different latency and request-count baselines. Features are exactly M02's five
numerical columns: event_count, error_count, error_rate, latency_mean_ms, latency_count.
The detector learns per-service median imputation (fallback zero if all missing) and
the 97.5th percentile of in-sample anomaly scores as a cutoff. Scores are `-score_samples`
so higher indicates more unusual behavior. It does **not** learn from evaluation labels.
Unknown services are rejected rather than silently treated as a known distribution.

A simple threshold comparator is fitted per service by taking the maximum normal
training feature value plus a small margin (max of 5% or 0.1). Any feature exceeding
its limit flags an anomaly. It is intentionally simple; it may match or outperform
the forest on strongly injected anomalies. No manual tuning on the held-out labels.

`ml.detectors.score` returns a typed score and all five observed values alongside
training median values as feature context. Feature context is not a causal attribution.

## Reproducible commands

First, generate a fresh synthetic M02 fixture:

```powershell
uv run --locked python -m incident_investigator.ingestion.generator --output artifacts/m03-data --seed 42
```

Then train and evaluate two detectors using the same held-out dataset:

```powershell
uv run --locked python -m incident_investigator.ml.cli --data artifacts/m03-data --output artifacts/m03-model --seed 42
```

The training command writes `metrics.json` and `isolation_forest.joblib`. It refuses
to overwrite an existing output directory. Its metrics include a confusion matrix,
precision, recall, F1, false-positive rate and per-scenario detected counts, plus
Python/library versions and the SHA-256 of the saved model. Read the metrics file:

```powershell
Get-Content artifacts/m03-model/metrics.json
```

**Security:** Joblib uses pickle serialization, which can execute code while loading.
Never load downloaded or untrusted model files, even if their filename ends in `.joblib`.
Model SHA-256 proves byte integrity against the recorded hash, not trustworthy origin.

## Evaluation caveats

- Dataset is synthetic, small and deliberately injected; reported scores do not indicate
  production performance. This is a held-out chronological partition, not blind evaluation.
- There are only 30 normal training windows per service; scored results may be unstable
  when seeds or distributions change.
- The per-service comparator and Isolation Forest use the same training observations.
  In-sample score quantile calibration is not a statistically independent validation set.
- A tree model's anomaly score does not prove root cause, failure mechanism or impact.
- The fixed seed and tree count are recorded; later M11 should use additional seeds,
  normal-only test distributions and perturbation scenarios without tuning test labels.
- Both baselines are trained on labeled-as-normal synthetic windows by construction; no
  sophisticated production label verification or online distribution drift monitor exists.
