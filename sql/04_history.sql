-- At t, look at the prior 30 days of terminal payments whose outcomes
-- arrived strictly before t. This range assumes the enforced fixed
-- 7-day delay and complete, integer-second event timestamps.
WITH history AS (
    SELECT p.payment_id, p.event_s, o.scenario_id, o.is_fraud,
           COUNT(*) OVER w AS term_mature,
           COALESCE(SUM(o.is_fraud) OVER w,0) AS term_fraud
    FROM payments p JOIN outcomes o USING(payment_id)
    WINDOW w AS (
        PARTITION BY terminal_key ORDER BY event_s
        RANGE BETWEEN 2592000 PRECEDING AND 604801 PRECEDING
    )
)
SELECT f.*, h.term_mature, h.term_fraud, h.scenario_id, h.is_fraud
FROM features f JOIN history h USING(payment_id)
ORDER BY f.event_s, f.payment_id;
