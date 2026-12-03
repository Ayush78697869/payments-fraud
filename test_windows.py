import sqlite3
import unittest
from baseline import sql, seeded_rank


class WindowTests(unittest.TestCase):
    def setUp(self):
        self.db = sqlite3.connect(":memory:")
        self.addCleanup(self.db.close)
        self.db.create_function("seeded_rank", 1, seeded_rank)
        self.db.executescript("""
        CREATE TABLE payments(payment_id, customer_key, terminal_key, event_s, amount_minor);
        CREATE TABLE outcomes(payment_id, is_fraud, scenario_id);
        INSERT INTO payments VALUES
            (1,1,2,395199,300),(2,1,2,395200,450),
            (3,1,2,1000000,550),(4,1,2,1000000,550);
        INSERT INTO outcomes VALUES (1,1,2),(2,1,2),(3,0,0),(4,0,0);
        """)
        self.db.execute(sql("01_features.sql"))

    def test_boundary_and_ties(self):
        rows = self.db.execute("SELECT n7,spend7 FROM features WHERE payment_id>=3")
        self.assertEqual(rows.fetchall(), [(1,450),(1,450)])

    def test_label_arriving_now_is_excluded(self):
        rows = self.db.execute(sql("04_history.sql")).fetchall()
        self.assertEqual(rows[-1][6:8], (1,1))
        self.db.execute("UPDATE outcomes SET is_fraud=0 WHERE payment_id=2")
        self.assertEqual(self.db.execute(sql("04_history.sql")).fetchall()[-1][6:8], (1,1))

    def test_queue_ties_and_cap(self):
        self.db.execute(sql("02_queue.sql"), {"capacity":1})
        ids = self.db.execute("SELECT payment_id FROM queue WHERE policy='amount' ORDER BY day")
        self.assertEqual(ids.fetchall(), [(2,), (3,)])


if __name__ == "__main__":
    unittest.main()
