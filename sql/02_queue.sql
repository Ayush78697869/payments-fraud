-- One investigation slot per payment. At day close, choose up to K per policy.
-- Outcome information is not loaded until these selections are saved.
CREATE TABLE queue AS
WITH scores AS (
    SELECT day, payment_id, 'amount' AS policy, amount_minor AS priority
    FROM features
    UNION ALL
    SELECT day, payment_id, 'random', seeded_rank(payment_id)
    FROM features
),
ranked AS (
    SELECT *, ROW_NUMBER() OVER (
        PARTITION BY policy, day ORDER BY priority DESC, payment_id ASC
    ) AS review_rank
    FROM scores
)
SELECT policy, day, payment_id, review_rank
FROM ranked
WHERE review_rank <= :capacity;
