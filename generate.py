"""Optional. Review the pinned upstream notebook before using --reviewed."""
import argparse
import ast
import base64
import hashlib
import json
import random
import sys
import time
from pathlib import Path
from urllib.request import urlopen

ROOT = Path(__file__).resolve().parent
SHA = "3906c03740e37ecf1606f548fa937a2e8664127f76a54edad43d1bd64e9a731b"
BLOB = "3af320f0098f23c11e7fb7ff8262d9cca59daffe"
URL = ("https://api.github.com/repos/Fraud-Detection-Handbook/"
       "fraud-detection-handbook/git/blobs/" + BLOB)
SOURCE = ROOT / "private" / "SimulatedDataset.ipynb"
NAMES = {"generate_customer_profiles_table", "generate_terminal_profiles_table",
         "get_list_terminals_within_radius", "generate_transactions_table", "add_frauds"}


def verified(data):
    if hashlib.sha256(data).hexdigest() != SHA:
        raise SystemExit("Notebook fingerprint differs. Stop and check the source.")
    return data


def download():
    with urlopen(URL, timeout=45) as response:
        data = verified(base64.b64decode(json.load(response)["content"]))
    SOURCE.parent.mkdir(exist_ok=True)
    SOURCE.write_bytes(data)
    print("Saved private/SimulatedDataset.ipynb. Read the source without running cells.")


def generate(full):
    import numpy as np
    import pandas as pd

    nb = json.loads(verified(SOURCE.read_bytes()))
    env = dict(pd=pd, np=np, random=random, time=time)
    # Read only the named function definitions. Do not run the notebook or its setup.
    for cell in nb["cells"]:
        src = "".join(cell["source"])
        if cell["cell_type"] != "code" or not src.startswith("def "):
            continue
        name = src.partition("(")[0][4:].strip()
        if name not in NAMES:
            continue
        tree = ast.parse(src)
        if len(tree.body) != 1 or not isinstance(tree.body[0], ast.FunctionDef):
            raise ValueError(name)
        exec(compile(tree, str(SOURCE), "exec"), env)
    if not NAMES.issubset(env):
        raise ValueError("Missing function")
    days, customers, terminals = (183, 5000, 10000) if full else (45, 500, 10000)
    dest = ROOT / "data" / ("full" if full else "regenerated")
    if dest.exists():
        raise SystemExit(f"Rename {dest} before rerunning to preserve the old run.")
    c = env["generate_customer_profiles_table"](customers, random_state=0)
    t = env["generate_terminal_profiles_table"](terminals, random_state=1)
    xy = t[["x_terminal_id", "y_terminal_id"]].to_numpy(dtype=float)
    c["available_terminals"] = c.apply(
        lambda row: env["get_list_terminals_within_radius"](row, xy, 5), axis=1)
    batches = []
    for i, row in c.iterrows():
        batch = env["generate_transactions_table"](row, nb_days=days)
        if not batch.empty:
            batches.append(batch)
        if (i+1) % 500 == 0:
            print(f"Customers generated: {i+1}/{customers}", flush=True)
    raw = pd.concat(batches, ignore_index=True).sort_values(
        "TX_DATETIME", kind="stable").reset_index(drop=True)
    del batches
    # Avoid displaying test-set fraud totals during a full run.
    import contextlib
    import io
    with contextlib.redirect_stdout(io.StringIO()):
        df = env["add_frauds"](c, t, raw)
    minor = np.rint(df.TX_AMOUNT * 100).astype("int64")
    keep = minor > 0
    excluded = int((~keep).sum())
    df = df.loc[keep]
    epoch = pd.Timestamp("1970-01-01")
    secs = ((df.TX_DATETIME - epoch) // pd.Timedelta(seconds=1)).astype("int64")
    pay = pd.DataFrame(dict(payment_id=df.index, event_s=secs, received_s=secs,
        customer_key=df.CUSTOMER_ID.astype(int), terminal_key=df.TERMINAL_ID.astype(int),
        amount_minor=minor.loc[keep]))
    labels = pd.DataFrame(dict(payment_id=df.index, available_s=secs+7*86400,
        is_fraud=df.TX_FRAUD, scenario_id=df.TX_FRAUD_SCENARIO))
    dest.mkdir(parents=True)
    hashes = {}
    for name, frame in [("payments", pay), ("outcomes", labels)]:
        f = dest / (name + ".csv")
        frame.to_csv(f, index=False, lineterminator="\n")
        with f.open("rb") as stream:
            hashes[f.name] = hashlib.file_digest(stream, "sha256").hexdigest()
    meta = dict(source_url=URL, source_sha256=SHA, days=days, customer_profiles=customers,
                terminals=terminals, customer_seed=0, terminal_seed=1, radius=5,
                removed_nonpositive=excluded, rows=len(pay), first_day="2018-04-01",
                python=sys.version.split()[0], numpy=np.__version__, pandas=pd.__version__,
                sha256=hashes)
    (dest/"manifest.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
    print(f"Created {len(pay):,} synthetic payments in {dest}.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("stage", choices=["download", "mini", "full"])
    parser.add_argument("--reviewed", action="store_true")
    a = parser.parse_args()
    if a.stage == "download":
        download()
    elif a.reviewed:
        generate(a.stage == "full")
    else:
        parser.error("First review the pinned source, then supply --reviewed.")
