-- Assumptions enforced at import: integer seconds, all events received on time.
-- 7 * 24 * 60 * 60 = 604800. A tie at t counts only after time t.
CREATE TABLE features AS
SELECT payment_id, event_s, date(event_s, 'unixepoch') AS day, amount_minor,
       COUNT(*) OVER w AS n7,
       COALESCE(SUM(amount_minor) OVER w, 0) AS spend7
FROM payments
WINDOW w AS (
  PARTITION BY customer_key ORDER BY event_s
  RANGE BETWEEN 604800 PRECEDING AND 1 PRECEDING
);
