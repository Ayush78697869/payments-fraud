"""A development-only study of the bundled demo. Use Python 3.12 or later."""
import argparse
import csv
import hashlib
import json
import sqlite3
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "data" / "demo"


def sql(name):
    return (ROOT / "sql" / name).read_text(encoding="utf-8")


def seeded_rank(key):
    return hashlib.sha256(f"42:{key}".encode("ascii")).hexdigest()


def read_into(db, name, manifest):
    f = DATA / (name + ".csv")
    with f.open("rb") as stream:
        if hashlib.file_digest(stream, "sha256").hexdigest() != manifest["sha256"][f.name]:
            raise ValueError(f"{f.name} changed. Restore the bundled copy.")
    columns = [row[1] for row in db.execute(f"PRAGMA table_info({name})")]
    with f.open(newline="", encoding="utf-8") as stream:
        rows = csv.reader(stream)
        if next(rows) != columns:
            raise ValueError("Unexpected columns")
        marks = ",".join("?" for _ in columns)
        db.executemany(f"INSERT INTO {name} VALUES ({marks})",
                       (tuple(int(x) for x in row) for row in rows))


def export(where, cursor):
    with where.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow([c[0] for c in cursor.description])
        writer.writerows(cursor)


def run(capacity):
    if capacity < 1:
        raise ValueError("K must be positive")
    meta = json.loads((DATA / "manifest.json").read_text(encoding="utf-8"))
    if meta["days"] != 45:
        raise ValueError("Development sample only. Do not open the full holdout.")
    db = sqlite3.connect(":memory:")
    db.create_function("seeded_rank", 1, seeded_rank, deterministic=True)
    db.execute("""CREATE TABLE payments(
        payment_id INTEGER PRIMARY KEY, event_s INTEGER, received_s INTEGER,
        customer_key INTEGER, terminal_key INTEGER, amount_minor INTEGER,
        CHECK(received_s = event_s), CHECK(amount_minor>0))""")
    read_into(db, "payments", meta)
    db.execute(sql("01_features.sql"))
    db.execute(sql("02_queue.sql"), {"capacity": capacity})

    # The queue already exists. Now simulate waiting until all outcomes mature.
    db.execute("""CREATE TABLE outcomes(
        payment_id INTEGER PRIMARY KEY, available_s INTEGER, is_fraud INTEGER,
        scenario_id INTEGER, CHECK(is_fraud IN (0,1)),
        CHECK((scenario_id>0) = is_fraud))""")
    read_into(db, "outcomes", meta)
    n, fraud, final = db.execute("""
        SELECT COUNT(*), SUM(is_fraud), MAX(available_s) FROM outcomes
    """).fetchone()
    joined = db.execute("""SELECT COUNT(*) FROM payments JOIN outcomes USING(payment_id)
                        WHERE available_s=event_s+604800""").fetchone()[0]
    nf, days = db.execute("SELECT COUNT(*),COUNT(DISTINCT day) FROM features").fetchone()
    assert n == joined == nf == meta["rows"] and days == 45
    params = {"as_of": final + 1}
    db.execute("CREATE TABLE metrics AS " + sql("03_results.sql"), params)
    db.commit()
    out = ROOT / "outputs" / f"k{capacity}"
    out.mkdir(exist_ok=True, parents=True)
    with sqlite3.connect(out / "demo.sqlite") as conn:
        db.backup(conn)
    conn.close()
    export(out/"queue.csv",db.execute("SELECT * FROM queue ORDER BY policy, day, review_rank"))
    export(out/"metrics.csv",db.execute("SELECT * FROM metrics ORDER BY policy"))
    print(f"Payments: {n:,} | UTC days: {days} | Fraud labels: {fraud:,} | K: {capacity}")
    print((out / "metrics.csv").read_text().strip())
    print(f"Output folder: {out}")
    db.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--k", type=int, default=50)
    run(parser.parse_args().k)
