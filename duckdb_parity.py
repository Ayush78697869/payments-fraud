"""Optional. Write Parquet features and compare every row with SQLite."""
import sqlite3
from pathlib import Path

import duckdb

root = Path(__file__).resolve().parent
out = root / "outputs" / "k50"
path = out / "demo.sqlite"
if not path.is_file():
    raise SystemExit("Run baseline.py --k 50 first.")
db = sqlite3.connect(path.as_uri() + "?mode=ro", uri=True)
fields = "payment_id, n7, spend7"
reference = db.execute("SELECT " + fields + " FROM features ORDER BY payment_id").fetchall()
db.close()
con = duckdb.connect()
con.read_csv(str(root/"data/demo/payments.csv"), header=True).create_view("payments")
con.execute("""
CREATE TABLE features AS
SELECT payment_id, COUNT(*) OVER w AS n7,
       CAST(COALESCE(SUM(amount_minor) OVER w,0) AS BIGINT) AS spend7
FROM payments
WINDOW w AS (PARTITION BY customer_key ORDER BY event_s
             RANGE BETWEEN 604800 PRECEDING AND 1 PRECEDING)
""")
matched = con.execute("SELECT " + fields + " FROM features ORDER BY payment_id").fetchall()
assert reference == matched
con.table("features").write_parquet(str(out/"features.parquet"))
print(f"Matched {len(matched):,} feature rows. See outputs/k50/features.parquet.")
