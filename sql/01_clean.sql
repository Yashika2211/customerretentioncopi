-- Label every raw row with the FIRST rule that removes it (NULL = keep).
-- One label per row means the removal counts always add up to the total.

CREATE OR REPLACE TABLE labelled AS
WITH overlap_checked AS (
    -- Both Excel sheets contain 1-9 Dec 2010. Keep the newer sheet's copy.
    SELECT *,
           source_sheet = 'Year 2009-2010'
               AND invoice_ts >= TIMESTAMP '2010-12-01' AS is_overlap
    FROM raw
),
numbered AS (
    -- Copy 1 of identical rows is kept, copies 2, 3, ... are duplicates.
    SELECT *,
           row_number() OVER (
               PARTITION BY is_overlap, invoice, stock_code, description, quantity,
                            invoice_ts, price, customer_id, country
           ) AS copy_number
    FROM overlap_checked
)
SELECT * EXCLUDE (is_overlap, copy_number),
       CASE
           WHEN is_overlap              THEN '1_sheet_overlap'
           WHEN copy_number > 1         THEN '2_exact_duplicate'
           WHEN customer_id IS NULL     THEN '3_missing_customer_id'
           WHEN invoice LIKE 'C%'       THEN '4_cancellation'
           WHEN quantity <= 0           THEN '5_zero_or_negative_quantity'
           WHEN price <= 0              THEN '6_zero_or_negative_price'
           WHEN upper(stock_code) IN (
                    'POST', 'DOT', 'C2', 'C3',              -- postage, carriage
                    'M', 'D', 'S', 'B', 'ADJUST', 'ADJUST2', -- manual, discount, samples, adjustments
                    'BANK CHARGES', 'AMAZONFEE', 'CRUK',    -- fees
                    'TEST001', 'TEST002')                   -- test items
                OR upper(stock_code) LIKE 'GIFT%'           -- gift vouchers
                                        THEN '7_not_a_product'
       END AS removed_by
FROM numbered;

-- Clean purchases: one row per product line on an invoice.
CREATE OR REPLACE TABLE purchases AS
SELECT invoice, upper(stock_code) AS stock_code, description, quantity, invoice_ts,
       price, quantity * price AS revenue, customer_id, country
FROM labelled
WHERE removed_by IS NULL;

-- Cancelled product lines, kept apart. Values are stored as positive numbers.
CREATE OR REPLACE TABLE returns AS
SELECT invoice, upper(stock_code) AS stock_code, description, -quantity AS quantity,
       invoice_ts, price, -quantity * price AS returned_value, customer_id, country
FROM labelled
WHERE removed_by = '4_cancellation'
  AND quantity < 0
  AND price > 0
  AND regexp_matches(stock_code, '^[0-9]{5}');  -- products only
