"""Run with python check_history.py. All times are minutes on a toy clock."""
import sqlite3
db = sqlite3.connect(":memory:")
db.executescript("""
CREATE TABLE payments (
 id INTEGER PRIMARY KEY, buyer TEXT, terminal TEXT,
 event_min INTEGER, received_min INTEGER, minor INTEGER
);
CREATE TABLE outcomes (
 id INTEGER PRIMARY KEY, available_min INTEGER, is_fraud INTEGER
);
-- Score id 7 at minute 100. The historical window is [40, 100).
INSERT INTO payments VALUES
 (1,'A','X', 39, 39,100),  -- too old
 (2,'A','X', 40, 40,200),  -- left boundary counts
 (3,'A','X', 55, 55,300),  -- payment known, label still pending
 (4,'A','X', 66,105,400),  -- event received too late
 (5,'B','X', 80, 80,500),  -- other buyer, same terminal
 (6,'A','X',100,100,600),  -- same time, exclude
 (7,'A','X',100,100,700),
 (8,'A','X',110,110,800),  -- future payment
 (9,'C','Y',120,120,900);  -- unseen customer and terminal
INSERT INTO outcomes VALUES
 (1,41,0),(2,60,1),(3,101,1),(5,90,0),(8,112,1);
""")
sql = """
WITH target AS (SELECT * FROM payments WHERE id = ?),
past AS (
  SELECT h.*, p.buyer AS current_buyer, p.terminal AS current_terminal,
         p.event_min AS t
  FROM target AS p JOIN payments AS h
    ON h.event_min >= p.event_min - 60
   AND h.event_min < p.event_min
   AND h.received_min < p.event_min
),
buyer_stats AS (
  SELECT COUNT(*) AS n, COALESCE(SUM(minor),0) AS spend
  FROM past WHERE buyer = current_buyer
),
terminal_stats AS (
  SELECT COUNT(*) AS mature, COALESCE(SUM(o.is_fraud),0) AS frauds
  FROM past AS h JOIN outcomes AS o ON o.id = h.id
   AND o.available_min < h.t
  WHERE h.terminal = h.current_terminal
)
SELECT n, spend, mature, frauds FROM buyer_stats CROSS JOIN terminal_stats
"""
def features(payment_id):
    return db.execute(sql, (payment_id,)).fetchone()

expected = (2, 500, 2, 1)
assert features(7) == expected
assert features(9) == (0, 0, 0, 0)
db.execute("UPDATE payments SET minor=9999 WHERE id IN (1,4,6,8)")
db.execute("UPDATE outcomes SET is_fraud=0 WHERE id=3")
assert features(7) == expected
db.execute("UPDATE outcomes SET available_min=100 WHERE id=3")
assert features(7) == expected
db.execute("UPDATE outcomes SET available_min=99 WHERE id=3")
assert features(7) == (2, 500, 3, 1)
print("Passed all five point-in-time checks.")
