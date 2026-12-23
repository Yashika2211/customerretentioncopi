"""Check the revenue estimate on the test window, then score today's customers.

Revenue at risk = churn probability x expected spend in the next 90 days.
Expected spend  = net spend in the last 365 days x 90 / 365, never below 0.

Run: python src/score.py
"""
import duckdb
import joblib
import pandas as pd

from config import DB_PATH, MODEL_PATH, REPORTS_DIR
from features import FEATURES

# Related features overlap, so one coefficient on its own can mislead.
# We add up contributions inside each group and explain the group.
REASON_GROUPS = {
    "recent": ["recency_days", "orders_90d", "spend_90d"],
    "habit": ["active_months", "orders_365d", "days_since_first_order"],
    "spend": ["spend_365d", "avg_order_value"],
    "range": ["distinct_products", "returned_365d"],
}


def expected_spend(data):
    return ((data["spend_365d"] - data["returned_365d"]) * 90 / 365).clip(lower=0)


def group_contributions(model, data):
    """How far each group pushes the score up (+) or down (-) from the average customer."""
    scaled = model[:-1].transform(data[FEATURES])
    contributions = pd.DataFrame(
        scaled * model[-1].coef_[0], columns=FEATURES, index=data.index)
    return pd.DataFrame(
        {group: contributions[columns].sum(axis=1) for group, columns in REASON_GROUPS.items()})


def plural(count, word):
    return f"{count:.0f} {word}" + ("" if count == 1 else "s")


def describe(group, row):
    return {
        "recent": f"Last order {plural(row.recency_days, 'day')} ago, "
                  f"{plural(row.orders_90d, 'order')} in the last 90 days",
        "habit": f"Bought in {plural(row.active_months, 'calendar month')} of the past year "
                 f"({plural(row.orders_365d, 'order')})",
        "spend": f"Spent £{row.spend_365d:,.0f} in the past year, "
                 f"£{row.avg_order_value:,.0f} per order",
        "range": f"Bought {plural(row.distinct_products, 'different product')}, "
                 f"returned £{row.returned_365d:,.0f}",
    }[group]


def two_reasons(contributions, data, raises_risk):
    """The two groups that push hardest up (or down), as plain sentences."""
    first, second = [], []
    for (_, pushes), row in zip(contributions.iterrows(), data.itertuples()):
        ordered = pushes.sort_values(ascending=not raises_risk)
        ordered = ordered[ordered > 0] if raises_risk else ordered[ordered < 0]
        sentences = [describe(group, row) for group in ordered.index[:2]] + ["", ""]
        first.append(sentences[0])
        second.append(sentences[1])
    return first, second


def check_revenue(model, test):
    """Compare the estimate with what test customers really spent."""
    probability = model.predict_proba(test[FEATURES])[:, 1]
    expected = expected_spend(test)
    stayed = test["churned"] == 0
    return pd.DataFrame([
        ("expected_spend_all_customers", expected.sum()),
        ("actual_spend_all_customers", test["future_spend_90d"].sum()),
        ("expected_spend_of_customers_who_stayed", expected[stayed].sum()),
        ("estimated_revenue_at_risk", (probability * expected).sum()),
        ("expected_spend_of_customers_who_churned", expected[~stayed].sum()),
    ], columns=["figure", "gbp"]).round(2)


def main():
    model = joblib.load(MODEL_PATH)
    with duckdb.connect(str(DB_PATH)) as db:
        test = db.sql("SELECT * FROM features WHERE split = 'test'").df()
        check = check_revenue(model, test)
        check.to_csv(REPORTS_DIR / "revenue_check.csv", index=False)
        print(check.to_string(index=False))

        today = db.sql("""
            SELECT f.*, s.segment
            FROM features f JOIN customer_segments s USING (customer_id)
            WHERE split = 'score'
        """).df()
        today["churn_probability"] = model.predict_proba(today[FEATURES])[:, 1]
        today["expected_spend_90d"] = expected_spend(today)
        today["revenue_at_risk"] = today["churn_probability"] * today["expected_spend_90d"]
        contributions = group_contributions(model, today)
        today["risk_reason_1"], today["risk_reason_2"] = two_reasons(contributions, today, True)
        today["safe_reason_1"], today["safe_reason_2"] = two_reasons(contributions, today, False)

        predictions = today.drop(columns=["cutoff", "split", "churned", "future_spend_90d"])
        predictions = predictions.sort_values("revenue_at_risk", ascending=False)
        db.execute("CREATE OR REPLACE TABLE predictions AS SELECT * FROM predictions")

        summary = db.sql("""
            SELECT segment, count(*) AS customers,
                   round(avg(churn_probability), 3) AS mean_churn_probability,
                   round(sum(expected_spend_90d), 2) AS expected_spend_90d_gbp,
                   round(sum(revenue_at_risk), 2) AS revenue_at_risk_gbp
            FROM predictions GROUP BY segment ORDER BY revenue_at_risk_gbp DESC
        """).df()
        summary.to_csv(REPORTS_DIR / "risk_by_segment.csv", index=False)
        print("\n" + summary.to_string(index=False))
        print("\nTotal revenue at risk: £{:,.2f}".format(predictions["revenue_at_risk"].sum()))
        print("\n" + predictions.head(8)[
            ["customer_id", "churn_probability", "revenue_at_risk", "risk_reason_1", "safe_reason_1"]
        ].to_string(index=False))


if __name__ == "__main__":
    main()
