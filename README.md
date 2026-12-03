# Card payment fraud detection

**Which payments should a fraud team review when it can investigate only 50 each day?** This development study compares transaction amount, customer behavior and terminal history at the same daily workload. It measures both the number of fraudulent payments reviewed and the share of fraudulent transaction value in the queue.

[Mac walkthrough after the five history checks](docs/mac-walkthrough.md) · [Explore the data](01_explore.ipynb) · [Train and compare models](02_first_model.ipynb)

## Findings

On the 45-day synthetic sample, ranking by amount put 86.00% of fraudulent value in the queue. It selected only 5 of 154 terminal-related fraud payments. The model comparison below uses the **same 16 later days** for every policy, with 800 reviews each.

| Review priority | Precision | Fraudulent value queued | Terminal frauds queued |
|---|---:|---:|---:|
| Amount | 32.75% | 86.87% | 1 / 70 |
| Customer behavior | 36.00% | 87.75% | 0 / 70 |
| Customer and terminal history | 37.25% | 87.46% | 17 / 70 |

Adding terminal history found 17 more terminal cases than customer behavior alone, while the fraction of fraudulent value queued fell by 0.29 percentage points. The preferred policy depends on the objective. Reference model results use scikit-learn 1.7.2 and can vary across versions.

## Study design

- 42,705 synthetic payments and 1,231 fraud labels across 45 UTC dates. CSV fingerprints and generator settings are recorded in the [manifest](data/demo/manifest.json).
- Customer counts and spending exclude equal-time events. Terminal statistics use only labels released strictly before scoring, with a simulated seven-day delay. Raw identifiers and scenario labels stay out of model inputs.
- Logistic regressions fit days 1–22. Days 23–29 allow outcomes to mature. Days 30–45 are a development comparison. At day close each policy ranks payments for review.
- SQLite and DuckDB independently compute historical counts and spending. The comparison script checks every row before exporting Parquet.

## Quick start

On macOS with Python 3.14 installed, run from the project root. Skip the first line if you already have a working .venv.

```bash
python3.14 -m venv .venv
./.venv/bin/python check_history.py
./.venv/bin/python -m unittest -v
./.venv/bin/python baseline.py --k 50
cat outputs/k50/metrics.csv
```

Install the notebook packages and verify the independent SQL implementation.

```bash
./.venv/bin/python -m pip install -r requirements.txt
./.venv/bin/python -m pip check
./.venv/bin/python duckdb_parity.py
```

Use the same environment as the notebook kernel. Run notebook 01 before 02. Compare capacities of 10, 25, 50 and 100. The [walkthrough](docs/mac-walkthrough.md) includes commands, expected counts, metric definitions, and the full-study protocol.

## Scope and data source

This version implements daily review only. It measures fraudulent value selected, with no observed savings, payment interventions or verification outcomes. One synthetic scenario is defined by amount alone and the small customer pool affects the fraud mix. The fixed-delay SQL assumes on-time events in whole seconds. The 183-day evaluation, calibrated verification policy and scoring API are planned work.

The synthetic data uses the [Fraud Detection Handbook simulator](https://fraud-detection-handbook.github.io/fraud-detection-handbook/Chapter_3_GettingStarted/SimulatedDataset.html) by Yann-Aël Le Borgne, Wissam Siblini, Bertrand Lebichot and Gianluca Bontempi. The optional generation script verifies a pinned upstream notebook before loading selected functions. The original notebook is distributed separately under [GNU GPL v3](https://github.com/Fraud-Detection-Handbook/fraud-detection-handbook/blob/main/LICENSE).
