-- RFM segments: Recency, Frequency, Monetary (net spend).
-- "Today" is the day after the last transaction in the data.

CREATE OR REPLACE TABLE customer_segments AS
WITH bought AS (
    SELECT customer_id,
           date_diff('day', max(invoice_ts)::DATE, DATE '2011-12-10') AS recency_days,
           count(DISTINCT invoice) AS orders,
           sum(revenue) AS gross_spend
    FROM purchases
    GROUP BY customer_id
),
returned AS (
    SELECT customer_id, sum(returned_value) AS returned_value
    FROM returns
    GROUP BY customer_id
),
rfm AS (
    SELECT customer_id, recency_days, orders, gross_spend,
           coalesce(returned_value, 0) AS returned_value,
           gross_spend - coalesce(returned_value, 0) AS net_spend
    FROM bought LEFT JOIN returned USING (customer_id)
),
scored AS (
    -- Scores run from 1 (worst) to 5 (best). percent_rank gives tied customers
    -- the same score; NTILE would split them at random.
    SELECT *,
           least(5, 1 + floor(5 * percent_rank() OVER (ORDER BY recency_days DESC)))::INT AS r_score,
           least(5, 1 + floor(5 * percent_rank() OVER (ORDER BY orders)))::INT AS f_score,
           least(5, 1 + floor(5 * percent_rank() OVER (ORDER BY net_spend)))::INT AS m_score
    FROM rfm
)
SELECT *,
       (f_score + m_score) / 2.0 AS value_score,
       CASE
           WHEN r_score >= 4 AND value_score >= 4 THEN 'Champions'
           WHEN r_score >= 3 AND value_score >= 3 THEN 'Loyal'
           WHEN r_score >= 4                      THEN 'Recent low-value'
           WHEN r_score = 3                       THEN 'Cooling low-value'
           WHEN value_score >= 3                  THEN 'Slipping high-value'
           ELSE                                        'Dormant'
       END AS segment
FROM scored;
