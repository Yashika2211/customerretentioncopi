"""Build the churn features table.

Run: python src/features.py
"""
import duckdb

from config import DB_PATH, REPORTS_DIR, SQL_DIR

# The columns a model may see. future_spend_90d and churned are deliberately absent.
FEATURES = [
    "recency_days",
    "days_since_first_order",
    "orders_365d",
    "orders_90d",
    "spend_365d",
    "spend_90d",
    "active_months",
    "avg_order_value",
    "distinct_products",
    "returned_365d",
]

SPLIT_REPORT = """
    SELECT split, cutoff, count(*) AS customers, round(100 * avg(churned), 1) AS churn_rate_pct
    FROM features
    GROUP BY split, cutoff
    ORDER BY cutoff
"""


def build_features(db):
    db.execute((SQL_DIR / "03_features.sql").read_text())


def main():
    with duckdb.connect(str(DB_PATH)) as db:
        build_features(db)
        table = db.sql(SPLIT_REPORT).df()
    table.to_csv(REPORTS_DIR / "churn_windows.csv", index=False)
    print(table.to_string(index=False))


if __name__ == "__main__":
    main()
