-- All outcomes must have matured first. Evaluate the fixed queue.
WITH truth AS (
    SELECT p.payment_id, p.amount_minor, o.is_fraud, o.scenario_id
    FROM payments p JOIN outcomes o USING(payment_id)
    WHERE o.available_s < :as_of
),
totals AS (
    SELECT SUM(is_fraud) AS frauds, SUM(is_fraud * amount_minor) AS value_at_risk
    FROM truth
)
SELECT q.policy, COUNT(*) AS reviews, SUM(t.is_fraud) AS confirmed,
       ROUND(100.0 * SUM(t.is_fraud) / COUNT(*), 2) AS precision_pct,
       ROUND(100.0 * SUM(t.is_fraud) / NULLIF(MAX(b.frauds),0),2) AS count_recall_pct,
       ROUND(100.0 * SUM(t.is_fraud * t.amount_minor)
           / NULLIF(MAX(b.value_at_risk),0),2) AS value_capture_pct
FROM queue q JOIN truth t USING(payment_id) CROSS JOIN totals b
GROUP BY q.policy ORDER BY q.policy;
