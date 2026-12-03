# Card payment fraud detection

**Which payments should a fraud team review when it can investigate only 50 a day?**

A point in time study in Python and SQL. It ranks each day's card payments for review in three ways, by amount, by customer behavior, and by customer plus terminal history, then scores every ranking at the same daily workload once the delayed fraud labels arrive.

[![Development study](https://github.com/Ayush78697869/payments-fraud/actions/workflows/study.yml/badge.svg)](https://github.com/Ayush78697869/payments-fraud/actions/workflows/study.yml)
![Python 3.12+](https://img.shields.io/badge/python-3.12%2B-3776AB?logo=python&logoColor=white)
![SQLite](https://img.shields.io/badge/SQLite-window%20functions-003B57?logo=sqlite&logoColor=white)
![DuckDB](https://img.shields.io/badge/DuckDB-parity%20check-FFF000?logo=duckdb&logoColor=black)
![scikit-learn](https://img.shields.io/badge/scikit--learn-logistic%20regression-F7931E?logo=scikitlearn&logoColor=white)

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="results/model_comparison_dark.png">
    <img alt="Three rankings compared at 50 reviews a day on days 30 to 45. Precision: amount 32.75%, customer behavior 36.00%, customer and terminal history 37.25%. Fraudulent value queued: 86.87%, 87.75%, 87.46%. Terminal frauds queued: 1, 0 and 17 of 70." src="results/model_comparison_light.png" width="830">
  </picture>
</p>

## Findings

* **Amount alone is a strong baseline.** Reviewing the 50 largest payments each day covers 5.3% of payments (2,250 of 42,705) and puts 86.00% of fraudulent value in the queue. A random queue of the same size holds 3.30%.
* **It is nearly blind to terminal fraud.** Payments at a compromised terminal have ordinary amounts. The amount queue caught 5 of 154.
* **Terminal history closes part of that gap.** On the same 16 later days, a logistic model with terminal history queued 17 of 70 terminal frauds. The amount ranking queued 1 and the customer model queued 0. Precision rose to 37.25%, and the share of fraudulent value stayed within 0.3 points of the best ranking.
* **The answer depends on capacity.** At 10 or 25 reviews a day the amount ranking still holds the most value. Terminal history starts to pay off at 50 and leads on every measure at 100.

| Review priority, 50 a day on days 30 to 45 | Precision | Fraud found | Fraudulent value queued | Terminal frauds queued |
|---|---:|---:|---:|---:|
| Amount | 32.75% | 262 of 485 | 86.87% | 1 of 70 |
| Customer behavior | 36.00% | 288 of 485 | **87.75%** | 0 of 70 |
| Customer and terminal history | **37.25%** | **298 of 485** | 87.46% | **17 of 70** |

The full tables, the capacity sweep and the caveats are in [FINDINGS.md](FINDINGS.md). The numbers behind every chart are in [results/](results).

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="results/blind_spot_dark.png">
    <img alt="Share of each fraud type that reached the amount queue at 50 reviews a day: large amount rule 20 of 20, customer amount shift 637 of 1,057, compromised terminal 5 of 154." src="results/blind_spot_light.png" width="830">
  </picture>
</p>

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="results/capacity_dark.png">
    <img alt="Amount ranking against a random queue at 10, 25, 50 and 100 reviews a day. Fraudulent value queued rises from 65.7% to 89.6% while precision falls from 88.4% to 16.4%." src="results/capacity_light.png" width="830">
  </picture>
</p>

## How it works

```mermaid
flowchart LR
    P["Payments<br/>42,705 rows, 45 days"] --> F["Point in time features<br/>SQL window functions"]
    F --> R["Three rankings<br/>amount, customer, customer + terminal"]
    R --> Q["Daily review queue<br/>top K, frozen at day close"]
    Q --> M["Metrics<br/>precision, recall, value queued"]
    O["Fraud outcomes<br/>arrive 7 days later"] --> M
    O -.->|only labels already released| F
```

* **Features only see the past.** Customer payment counts and spending cover the previous seven days and exclude payments made in the same second.
* **Labels arrive late.** Every fraud outcome is released seven days after the payment. Terminal fraud history counts only outcomes released strictly before the payment being scored.
* **The queue is frozen before outcomes are loaded.** `baseline.py` writes each day's queue first and reads the outcome file afterwards.
* **Raw identifiers and scenario labels stay out of the model inputs.**
* **Two engines agree.** SQLite builds the features and DuckDB rebuilds them independently. `duckdb_parity.py` compares all 42,705 rows.
* **The boundaries are tested.** Five point in time checks on a toy clock and three unit tests cover the window edges, equal time ties and the queue cap.

| Days | Use |
|---|---|
| 1 to 22 | Fit two logistic regressions, one on customer behavior and one that adds terminal history |
| 23 to 29 | Wait for the training outcomes to mature |
| 30 to 45 | Compare the three rankings on the same 800 reviews |

## Run it

The baseline needs only the standard library. Use Python 3.12 or later.

```bash
git clone https://github.com/Ayush78697869/payments-fraud.git
cd payments-fraud
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate

python check_history.py          # five point in time checks
python -m unittest -v            # window, tie and queue cap tests
python baseline.py --k 50        # SQL baseline, writes outputs/k50
```

```text
Payments: 42,705 | UTC days: 45 | Fraud labels: 1,231 | K: 50
policy,reviews,confirmed,precision_pct,count_recall_pct,value_capture_pct
amount,2250,662,29.42,53.78,86.0
random,2250,53,2.36,4.31,3.3
```

Install the analysis packages to check the SQL in a second engine, open the notebooks and rebuild the results.

```bash
pip install -r requirements.txt
python duckdb_parity.py          # DuckDB recomputes every feature row
python make_report.py            # rebuilds the tables and charts in results/
```

Run [01_explore.ipynb](01_explore.ipynb) before [02_first_model.ipynb](02_first_model.ipynb). Both are committed with their outputs.

## What is in the repo

| Path | What it does |
|---|---|
| [baseline.py](baseline.py) | Loads the sample into SQLite, builds features, freezes the daily queue, then scores it |
| [sql/](sql) | Features, queue, results and terminal history, one query per file |
| [check_history.py](check_history.py), [test_windows.py](test_windows.py) | Point in time checks and unit tests |
| [duckdb_parity.py](duckdb_parity.py) | Recomputes the features in DuckDB and compares every row |
| [01_explore.ipynb](01_explore.ipynb) | Where the amount ranking fails, by fraud type and by capacity |
| [02_first_model.ipynb](02_first_model.ipynb) | Two logistic models against the amount baseline |
| [make_report.py](make_report.py), [results/](results) | Result tables and the charts on this page |
| [generate.py](generate.py) | Optional. Regenerates the data from the pinned upstream simulator |
| [data/demo/](data/demo) | 42,705 synthetic payments, 1,231 fraud labels and a manifest with file fingerprints |

## Scope and limits

* The data is synthetic. One of the three fraud scenarios is defined by amount alone, which favors the amount ranking, and the small pool of 500 customer profiles affects the fraud mix.
* Days 30 to 45 were inspected while the study was built. The model comparison is a development result, not a holdout estimate.
* The study measures fraudulent value placed in the queue. It does not observe savings, payment interventions or verification outcomes.
* The SQL assumes a fixed seven day label delay and events that arrive on time, in whole seconds.
* Planned work: the 183 day evaluation, a calibrated verification policy and a scoring API.

The results on this page were regenerated with Python 3.13, pandas 3.0.5 and scikit-learn 1.9.1. Small differences are possible under other versions.

## Data source

The synthetic data uses the [Fraud Detection Handbook simulator](https://fraud-detection-handbook.github.io/fraud-detection-handbook/Chapter_3_GettingStarted/SimulatedDataset.html) by Yann-Aël Le Borgne, Wissam Siblini, Bertrand Lebichot and Gianluca Bontempi. The optional generation script verifies a pinned upstream notebook before loading selected functions. The original notebook is distributed separately under [GNU GPL v3](https://github.com/Fraud-Detection-Handbook/fraud-detection-handbook/blob/main/LICENSE).
