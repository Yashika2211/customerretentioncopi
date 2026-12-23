"""Clean the raw data, segment customers and save the Phase 1 results.

Run: python src/clean.py
"""
import duckdb

from config import DB_PATH, RAW_PARQUET, REPORTS_DIR, SQL_DIR

REMOVAL_REPORT = """
    WITH rules(rule) AS (
        VALUES ('1_sheet_overlap'), ('2_exact_duplicate'), ('3_missing_customer_id'),
               ('4_cancellation'), ('5_zero_or_negative_quantity'),
               ('6_zero_or_negative_price'), ('7_not_a_product'), ('kept')
    )
    -- LEFT JOIN so that a rule that removed nothing still shows up as 0.
    SELECT rule,
           count(labelled.invoice) AS rows,
           round(100.0 * count(labelled.invoice) / (SELECT count(*) FROM raw), 2) AS pct_of_raw,
           round(coalesce(sum(quantity * price), 0), 2) AS signed_value_gbp
    FROM rules LEFT JOIN labelled ON rule = coalesce(removed_by, 'kept')
    GROUP BY rule
    ORDER BY rule
"""

SEGMENT_REPORT = """
    SELECT segment,
           count(*) AS customers,
           round(100.0 * count(*) / sum(count(*)) OVER (), 1) AS pct_customers,
           round(sum(net_spend), 2) AS net_spend_gbp,
           round(100.0 * sum(net_spend) / sum(sum(net_spend)) OVER (), 1) AS pct_spend,
           median(recency_days) AS median_recency_days,
           median(orders) AS median_orders
    FROM customer_segments
    GROUP BY segment
    ORDER BY net_spend_gbp DESC
"""

MONTHLY_REPORT = """
    SELECT date_trunc('month', invoice_ts)::DATE AS month,
           round(sum(revenue), 2) AS revenue_gbp,
           count(DISTINCT customer_id) AS customers,
           count(DISTINCT invoice) AS orders
    FROM purchases
    GROUP BY month
    ORDER BY month
"""

KEY_FIGURES = """
    WITH anonymous AS (
        -- Rows that fail only because the customer ID is missing.
        SELECT sum(quantity * price) AS revenue FROM labelled
        WHERE removed_by = '3_missing_customer_id'
          AND invoice NOT LIKE 'C%' AND quantity > 0 AND price > 0
          AND regexp_matches(stock_code, '^[0-9]{5}')
    ),
    ranked AS (
        SELECT net_spend, percent_rank() OVER (ORDER BY net_spend DESC) AS position
        FROM customer_segments
    )
    SELECT 'customers' AS figure, count(*)::DOUBLE AS value FROM customer_segments
    UNION ALL SELECT 'orders', count(DISTINCT invoice) FROM purchases
    UNION ALL SELECT 'purchase_revenue_gbp', round(sum(revenue), 2) FROM purchases
    UNION ALL SELECT 'returned_value_gbp', round(sum(returned_value), 2) FROM returns
    UNION ALL SELECT 'pct_revenue_without_customer_id',
        round(100 * revenue / (revenue + (SELECT sum(revenue) FROM purchases)), 1) FROM anonymous
    UNION ALL SELECT 'pct_customers_with_one_order',
        round(100.0 * count(*) FILTER (orders = 1) / count(*), 1) FROM customer_segments
    UNION ALL SELECT 'pct_net_spend_from_top_10pct_customers',
        round(100 * sum(net_spend) FILTER (position <= 0.1) / sum(net_spend), 1) FROM ranked
    UNION ALL SELECT 'customers_with_zero_or_negative_net_spend',
        count(*) FROM customer_segments WHERE net_spend <= 0
"""

REPORTS = {
    "key_figures": KEY_FIGURES,
    "cleaning_report": REMOVAL_REPORT,
    "segment_report": SEGMENT_REPORT,
    "monthly_report": MONTHLY_REPORT,
}


def main():
    REPORTS_DIR.mkdir(exist_ok=True)
    with duckdb.connect(str(DB_PATH)) as db:
        db.execute(f"CREATE OR REPLACE TABLE raw AS SELECT * FROM '{RAW_PARQUET}'")
        db.execute((SQL_DIR / "01_clean.sql").read_text())
        db.execute((SQL_DIR / "02_segments.sql").read_text())
        for name, query in REPORTS.items():
            table = db.sql(query).df()
            table.to_csv(REPORTS_DIR / f"{name}.csv", index=False)
            print(f"\n{name}\n{table.to_string(index=False)}")


if __name__ == "__main__":
    main()
