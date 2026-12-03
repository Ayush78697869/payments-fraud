# Run the development study on macOS

## Start here after the five history checks pass

Keep your existing project folder and Python 3.14 virtual environment. If starting from a fresh clone, follow the [quick start](../README.md#quick-start) first.

1. Open the folder containing baseline.py in VS Code. Use **Terminal → New Terminal**. Run `pwd` and `ls baseline.py requirements.txt`. Both files should be listed.
2. Press **⌘ Shift X**. Check that **Python** and **Jupyter** by Microsoft are enabled. Search for `@id:ms-python.python` and `@id:ms-toolsai.jupyter` and install any missing extension. SQLite Viewer is optional.
3. Press **⌘ Shift P** and run **Python: Select Interpreter**. Select the project's `.venv`. If it is missing, run `./.venv/bin/python -c "import sys; print(sys.executable)"` and use **Enter interpreter path** to select the printed path.
4. Run `./.venv/bin/python --version`. A Python 3.14.x version is expected for this setup. All commands below are terminal commands unless explicitly marked for a notebook.

## 5. Run the SQL unit tests

```bash
./.venv/bin/python -m unittest -v
```

Expect three tests ending in OK. These are separate from the five checks in check_history.py. Read test_windows.py to see which transactions must be excluded at the exact window boundary.

## 6. Build and inspect the baseline

~~~zsh
./.venv/bin/python baseline.py --k 50
cat outputs/k50/metrics.csv
head -n 6 outputs/k50/queue.csv
~~~

Expect 42,705 payments, 45 UTC dates, 1,231 fraudulent payments and 2,250 reviews per policy. The two policies are alternatives. Adding their review counts would double the intended team budget.

| Daily selection | Reviews | Confirmed | Precision | Count recall | Fraud value captured |
|---|---:|---:|---:|---:|---:|
| Largest amounts | 2,250 | 662 | 29.42% | 53.78% | 86.00% |
| Reproducible random ranking | 2,250 | 53 | 2.36% | 4.31% | 3.30% |

Precision is the fraction of reviews that were fraud. Count recall is the fraction of all fraud payments queued. Value capture is the fraction of all fraudulent payment amounts queued. Financial losses prevented cannot be inferred.

In Explorer, expand outputs > k50 and click demo.sqlite. If VS Code prompts for an editor, choose **Open With > SQLite Viewer**. Inspect payments, features, queue, outcomes and metrics. For a text-only alternative, open the CSVs. Running again at the same K replaces that K's generated outputs. Close open database views before rerunning.

### Read the SQL in this order

1. Open sql/01_features.sql. RANGE selects prior activity by elapsed seconds. Seven days equals 604,800 seconds. The window ends one second earlier to exclude ties. This assumes on-time events at whole-second resolution.
2. Open sql/02_queue.sql. ROW_NUMBER resets per policy and UTC date. Payment ID breaks ties. The Python script creates this table before loading outcomes.
3. Open sql/03_results.sql. Inspect the denominator of each ratio. The script moves the reporting cutoff to after the last outcome has arrived.
4. Set a breakpoint by clicking beside the line in baseline.py that calls read_into for outcomes. Press F5 (or Fn+F5 on some Macs) and choose **Python Debugger > Python File** if prompted. At the breakpoint, inspect db.execute("SELECT count(*) FROM queue").fetchone() in the Debug Console. Expect 4500 across both alternative policies at K = 50. Continue with F5.

## 7. Install the analysis packages

These commands require internet access. Keep working in the project terminal.

~~~zsh
./.venv/bin/python -m pip install -r requirements.txt
./.venv/bin/python -m pip check
./.venv/bin/python -c "import pandas,numpy,matplotlib,duckdb,sklearn,ipykernel,pytest; print('Imports OK')"
./.venv/bin/python -m pytest -q
./.venv/bin/python duckdb_parity.py
~~~

Expect "No broken requirements found", "Imports OK", 3 passed and "Matched 42,705 feature rows." DuckDB reads the payments CSV and writes outputs/k50/features.parquet. It compares customer counts and spending against SQLite for every payment. NumPy and pandas transform data, matplotlib plots results, and scikit-learn fits the models.

The requirements use version ranges. Record the successful local environment so you can recreate it later.

~~~zsh
./.venv/bin/python -m pip freeze > requirements-macos-lock.txt
~~~

## 8. Use the first notebook

1. Click 01_explore.ipynb in the VS Code Explorer.
2. At the top right click **Select Kernel**. If needed select **Select Another Kernel > Python Environments**. Pick the project’s .venv.
3. Click the first code cell and press Shift+Return. Confirm that the printed path ends in payments-fraud/.venv/bin/python. If it points to Anaconda or a global interpreter, switch kernels.
4. Use Shift+Return on each code cell in order. Read the questions between cells. Expect a table and a chart showing that only 5 of 154 terminal-scenario frauds were queued.
5. Run the commands below in the terminal. Return to the notebook and rerun the capacity comparison cell. Save with Command+S.

~~~zsh
./.venv/bin/python baseline.py --k 10
./.venv/bin/python baseline.py --k 25
./.venv/bin/python baseline.py --k 100
~~~

For the amount queue, value capture is 65.65%, 82.23%, 86.00% and 89.61% at K = 10, 25, 50 and 100. How many extra reviews does moving from 25 to 50 require over 45 days? How many more confirmed payments do you find?

## 9. Train the first two models

Open 02_first_model.ipynb, choose the same .venv kernel and run the cells in order. Use **Restart** and then **Run All** to confirm the notebook works from a clean kernel.

1. Read sql/04_history.sql. It counts terminal activity with outcomes already available. The upper window boundary is 604,801 seconds in the past. That extra second excludes a label arriving at the exact scoring time. With variable delays, replace this shortcut with an explicit availability filter.
2. Check the printed counts. Expect 20,879 training payments, 15,169 evaluation payments and 16 evaluation dates. Days 23–29 are a waiting period. The final 16 days are a development comparison on data you have already inspected.
3. Compare two scaled logistic regressions. One uses payment and customer behavior. One adds mature terminal history. Neither uses current labels, scenario IDs or raw identifiers as predictors.
4. Read the last table. The columns on a 0–1 scale are fractions. Reference results below use scikit-learn 1.7.2. Small differences are possible under other package versions.

| Policy on days 30–45 | Reviews | Terminal fraud queued / 70 | Precision | Value capture |
|---|---:|---:|---:|---:|
| Amount | 800 | 1 | 32.75% | 86.87% |
| Customer model | 800 | 0 | 36.00% | 87.75% |
| Customer + terminal | 800 | 17 | 37.25% | 87.46% |

Compare rows within this table. The earlier 45-day table has a different denominator. Notice that adding terminal history improves terminal recall and precision at 50 even though overall average precision falls. Explain how a ranking metric over the whole population can differ from a metric measured at a particular cutoff.

## 10. Make an original contribution

Before changing any files, use **File > Save As** on notebook 02 to create 03_my_experiment.ipynb. Click **+ Code** below the evaluation cell and enter this code.

~~~python
rows = []
for capacity in [10, 25, 50, 100]:
    for name in ["amount_minor", "customer_model", "plus_terminal"]:
        rows.append({"k": capacity, **evaluate(name)})
capacity = 50
frontier = pd.DataFrame(rows)
frontier.pivot(index="k", columns="policy", values="value_capture").plot(
    marker="o", ylabel="Share of fraudulent value queued",
    xlabel="Daily review capacity", title="16-day development comparison"
)
~~~

Change value_capture to terminal_hits and update the y-axis label. Which policy would you recommend to a lead who cares most about the value of queued fraud? What about a lead responsible for terminal-related cases? Choose one new feature to test next, such as whether the customer used that terminal in the prior 30 days. Exclude equal-time events. Include an indicator for customers with no history. Add a boundary test before using the feature.

Use **Explorer > New File** to create FINDINGS.md. Record your hypothesis, dates, workload, model inputs, measured differences, limitations and recommended next experiment. Distinguish your own work from the supplied starter code.

## 11. Publish your experiment

If working from a ZIP, keep the original folder and use a separate clone. From the project root run the following once. Choose a fresh destination if ../payments-fraud-github already exists. Proceed only if cloning succeeds.

```bash
git clone https://github.com/Ayush78697869/payments-fraud.git ../payments-fraud-github
```

Clear notebook outputs and save. Copy only your new experiment and findings to the clone. Skip copying if you started in a clone.

```bash
cp -i 03_my_experiment.ipynb FINDINGS.md ../payments-fraud-github/
cd ../payments-fraud-github
```

For further coding in the clone, create its own virtual environment. To commit the two files, check the remote and staged changes first.

```bash
git remote -v
git add 03_my_experiment.ipynb FINDINGS.md
git diff --cached --stat
```

Confirm the remote points to this repository and that only intended files are staged. Posting to the public repository makes the files visible to everyone. Clear notebook outputs that reveal local paths. Do not publish credentials or private data.

```bash
git commit -m "Compare review capacity and terminal-fraud recall"
git push origin main
```

If signing in is required, use your GitHub account through VS Code's Source Control menu. Do not force a push. If you are a contributor without write access, use a fork and pull request.

## 12. Move to the full study when ready

The included CSVs are synthetic outputs from the [Fraud Detection Handbook](https://fraud-detection-handbook.github.io/fraud-detection-handbook/Chapter_3_GettingStarted/SimulatedDataset.html) by Yann-Aël Le Borgne, Wissam Siblini, Bertrand Lebichot and Gianluca Bontempi. The original notebook is separate and its code is licensed under GNU GPL v3.0. Read the [repository and license](https://github.com/Fraud-Detection-Handbook/fraud-detection-handbook) before reusing or redistributing source. The kit excludes the upstream notebook.

The development run uses 500 customer profiles, 10,000 terminals and 45 days. Smaller customer pools materially change the simulated fraud mix. The full run uses 5,000 profiles, 10,000 terminals and 183 days. The run manifest records inputs, source fingerprint, versions and hashes. The wrapper concatenates per-customer data, sorts equal-time events stably, removes nonpositive amounts, splits labels from inputs and simulates a fixed seven-day outcome delay. Event, receipt and availability timestamps are UTC epoch seconds. Amounts are integer hundredths of a synthetic currency.

~~~zsh
./.venv/bin/python generate.py download
~~~

The command downloads one pinned public notebook and checks its SHA-256 fingerprint. Read private/SimulatedDataset.ipynb without running its cells. Read generate.py. It loads five specific generator definitions only after you supply --reviewed. If you are comfortable with that code, choose one or both commands.

~~~zsh
./.venv/bin/python generate.py mini --reviewed
./.venv/bin/python generate.py full --reviewed
~~~

The first writes data/regenerated. The second writes data/full and may require several GB of available memory. Neither replaces the bundled sample. Version changes may alter regenerated data. Use the bundled sample for the reference counts.

### Continue the original study

Keep the mini notebooks unchanged. The baseline script deliberately loads data/demo only. Create a separate pipeline for data/full. Mini and full use related seeds and customer profiles. The future final dates are fresh, but the larger run is not an independent external dataset.

1. Create build_features.py. Read data/full/payments.csv into DuckDB and adapt duckdb_parity.py. Partition by date when writing Parquet. Build historical features with fixed window boundaries. Compare 1,000 rows against the SQLite reference. Keep full labels out of exploratory tables.
2. Create train.py. Warm up days 1–30, fit on 31–90 and wait through day 97. Add XGBoost, MLflow and SHAP at this point with the command below. Fit preprocessing on training data only. Compare with rules and logistic regression on earlier rolling folds.
3. Create calibrate.py and policy.py. Fit calibration on days 98–111 after outcomes mature. Choose the immediate verification threshold and daily ranking on days 119–139. Use a validation budget of 5 legitimate challenges per 1,000 legitimate payments. Freeze everything after day 146.
4. Create evaluate.py. Score days 147–183 once. Read final outcomes after day 190. Compare all policies on the same dates. Report count and value capture, precision, legitimate challenges, scenario breakdown and paired uncertainty.
5. Only then add the scoring API, decision ledger, least-privilege roles, idempotent retries, monitoring and rollback from the eight-week plan. These are separate milestones. This version only implements after-close review.

~~~zsh
# Only for the later modeling stage
./.venv/bin/python -m pip install xgboost mlflow shap
~~~

## Troubleshooting

| Symptom | First check |
|---|---|
| Cannot find baseline.py | Run pwd and ls baseline.py. Open the inner folder containing the script. |
| No .venv/bin/python | Confirm you are in the project root and created the Mac environment from the quick start. |
| No notebook kernel | Verify ipykernel imports with the project interpreter. Reload the window and choose Python Environments. |
| ModuleNotFoundError | Print sys.executable in the notebook. Compare it with the interpreter used for pip. |
| Database locked | Close SQLite Viewer, finish notebook cells or restart the notebook kernel, then rerun the baseline. |
| A CSV checksum differs | Copy the original unedited data/demo CSV from the ZIP. Keep .gitattributes so Git preserves the original bytes. |
| Package download blocked | Complete the offline baseline first. Retry on a permitted connection. Do not disable certificate checks. |
| Source download fails | Continue with the included CSVs. Keep the source fingerprint check enabled. |

