-- One row per customer per cutoff date.
-- Features use the 365 days BEFORE the cutoff. The label uses the 90 days FROM the cutoff.

CREATE OR REPLACE TABLE snapshots (cutoff DATE, split VARCHAR);
INSERT INTO snapshots VALUES
    ('2010-12-14', 'train'),
    ('2011-03-14', 'train'),
    ('2011-06-12', 'validation'),
    ('2011-09-10', 'test'),
    ('2011-12-10', 'score');   -- the day after the data ends: outcome unknown

CREATE OR REPLACE TABLE features AS
WITH orders AS (
    -- One row per invoice.
    SELECT customer_id, invoice, min(invoice_ts) AS order_ts, sum(revenue) AS order_value
    FROM purchases
    GROUP BY customer_id, invoice
),
order_features AS (
    SELECT cutoff, split, customer_id,
           date_diff('day', max(order_ts)::DATE, cutoff) AS recency_days,
           date_diff('day', min(order_ts)::DATE, cutoff) AS days_since_first_order,
           count(*) AS orders_365d,
           count(*) FILTER (order_ts >= cutoff - INTERVAL 90 DAY) AS orders_90d,
           sum(order_value) AS spend_365d,
           coalesce(sum(order_value) FILTER (order_ts >= cutoff - INTERVAL 90 DAY), 0) AS spend_90d,
           count(DISTINCT date_trunc('month', order_ts)) AS active_months
    FROM snapshots JOIN orders
      ON order_ts < cutoff AND order_ts >= cutoff - INTERVAL 365 DAY
    GROUP BY cutoff, split, customer_id
),
product_features AS (
    SELECT cutoff, customer_id, count(DISTINCT stock_code) AS distinct_products
    FROM snapshots JOIN purchases
      ON invoice_ts < cutoff AND invoice_ts >= cutoff - INTERVAL 365 DAY
    GROUP BY cutoff, customer_id
),
return_features AS (
    SELECT cutoff, customer_id, sum(returned_value) AS returned_365d
    FROM snapshots JOIN returns
      ON invoice_ts < cutoff AND invoice_ts >= cutoff - INTERVAL 365 DAY
    GROUP BY cutoff, customer_id
),
future AS (
    -- Used for the label and the revenue check only, never as a feature.
    SELECT cutoff, customer_id, sum(order_value) AS future_spend_90d
    FROM snapshots JOIN orders
      ON order_ts >= cutoff AND order_ts < cutoff + INTERVAL 90 DAY
    GROUP BY cutoff, customer_id
)
SELECT o.*,
       spend_365d / orders_365d AS avg_order_value,
       coalesce(distinct_products, 0) AS distinct_products,
       coalesce(returned_365d, 0) AS returned_365d,
       CASE WHEN split <> 'score' THEN (future_spend_90d IS NULL)::INT END AS churned,
       CASE WHEN split <> 'score' THEN coalesce(future_spend_90d, 0) END AS future_spend_90d
FROM order_features o
LEFT JOIN product_features USING (cutoff, customer_id)
LEFT JOIN return_features USING (cutoff, customer_id)
LEFT JOIN future USING (cutoff, customer_id)
ORDER BY cutoff, customer_id;
