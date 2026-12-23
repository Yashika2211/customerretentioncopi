"""Fit the chosen settings and measure them on the test window.

Settings were fixed in tune.py before this script was first run.
Run: python src/evaluate.py
"""
import duckdb
import joblib
import numpy as np
import pandas as pd
from sklearn.metrics import (
    average_precision_score, brier_score_loss, precision_score, recall_score,
)

from config import DB_PATH, MODEL_PATH, REPORTS_DIR
from features import FEATURES
from models import make_lightgbm, make_logistic

THRESHOLD = 0.5      # flag a customer when churn is more likely than not
RULE_DAYS = 90       # simple rule: no order in the last 90 days means churn
BOOTSTRAP_RUNS = 1000


def rule_probability(fit_data, data):
    """Give each side of the rule the churn rate seen in the fitting data."""
    fit_flag = fit_data["recency_days"] > RULE_DAYS
    rate_if_flagged = fit_data.loc[fit_flag, "churned"].mean()
    rate_if_not = fit_data.loc[~fit_flag, "churned"].mean()
    return np.where(data["recency_days"] > RULE_DAYS, rate_if_flagged, rate_if_not)


def metrics(name, actual, flagged, ranking, probability):
    return {
        "model": name,
        "flagged": int(flagged.sum()),
        "precision": precision_score(actual, flagged),
        "recall": recall_score(actual, flagged),
        "pr_auc": average_precision_score(actual, ranking),
        "brier": brier_score_loss(actual, probability),
        "mean_predicted": probability.mean(),
        "actual_rate": actual.mean(),
    }


def calibration_table(name, actual, probability):
    """Group customers by predicted risk and compare with what happened."""
    table = pd.DataFrame({"actual": actual.to_numpy(), "predicted": probability})
    if table["predicted"].nunique() <= 10:
        table["bin"] = table["predicted"].rank(method="dense").astype(int)  # the rule has 2 values
    else:
        table["bin"] = pd.qcut(table["predicted"], 10, labels=False, duplicates="drop") + 1
    table = table.groupby("bin").agg(
        customers=("actual", "size"), predicted=("predicted", "mean"), actual=("actual", "mean")
    ).reset_index()
    table.insert(0, "model", name)
    return table


def bootstrap_gap(actual, first, second):
    """95% range for PR-AUC(first) - PR-AUC(second), by resampling customers."""
    rng = np.random.default_rng(42)
    actual, first, second = map(np.asarray, (actual, first, second))
    gaps = []
    for _ in range(BOOTSTRAP_RUNS):
        rows = rng.integers(0, len(actual), len(actual))
        gaps.append(average_precision_score(actual[rows], first[rows])
                    - average_precision_score(actual[rows], second[rows]))
    return np.percentile(gaps, [2.5, 97.5])


def equal_effort_table(actual, rankings, contacts):
    """If we can contact only this many customers, how many churners does each method find?"""
    rows = []
    for name, ranking in rankings.items():
        # Stable sort: ties keep customer ID order, so the result can be repeated.
        chosen = np.argsort(-np.asarray(ranking), kind="stable")[:contacts]
        found = actual.to_numpy()[chosen].sum()
        rows.append({"model": name, "contacted": contacts, "churners_found": found,
                     "precision": found / contacts, "recall": found / actual.sum()})
    return pd.DataFrame(rows)


def main():
    with duckdb.connect(str(DB_PATH), read_only=True) as db:
        data = db.sql("SELECT * FROM features WHERE split <> 'score'").df()
    # Validation labels end the day before the test cutoff, so using them to fit is safe.
    fit_data = data[data["split"].isin(["train", "validation"])]
    test = data[data["split"] == "test"]
    actual = test["churned"]

    logistic = make_logistic(C=0.1).fit(fit_data[FEATURES], fit_data["churned"])
    lightgbm = make_lightgbm(num_leaves=4, n_estimators=200).fit(
        fit_data[FEATURES], fit_data["churned"])

    p_rule = rule_probability(fit_data, test)
    p_logistic = logistic.predict_proba(test[FEATURES])[:, 1]
    p_lightgbm = lightgbm.predict_proba(test[FEATURES])[:, 1]

    results = pd.DataFrame([
        metrics("simple_rule", actual, test["recency_days"] > RULE_DAYS, test["recency_days"], p_rule),
        metrics("logistic", actual, p_logistic >= THRESHOLD, p_logistic, p_logistic),
        metrics("lightgbm", actual, p_lightgbm >= THRESHOLD, p_lightgbm, p_lightgbm),
    ]).round(4)
    results.to_csv(REPORTS_DIR / "test_metrics.csv", index=False)
    print(results.to_string(index=False))

    rankings = {"simple_rule": test["recency_days"], "logistic": p_logistic, "lightgbm": p_lightgbm}
    rule_flags = int((test["recency_days"] > RULE_DAYS).sum())
    effort = pd.concat([
        equal_effort_table(actual, rankings, contacts) for contacts in [430, rule_flags]
    ]).round(4)
    effort.to_csv(REPORTS_DIR / "test_equal_effort.csv", index=False)
    print("\n" + effort.to_string(index=False))

    gaps = []
    for name, first, second in [
        ("logistic - simple_rule", p_logistic, test["recency_days"]),
        ("lightgbm - simple_rule", p_lightgbm, test["recency_days"]),
        ("lightgbm - logistic", p_lightgbm, p_logistic),
    ]:
        low, high = bootstrap_gap(actual, first, second)
        gap = average_precision_score(actual, first) - average_precision_score(actual, second)
        gaps.append({"comparison": name, "pr_auc_gap": gap, "low_95": low, "high_95": high})
    gaps = pd.DataFrame(gaps).round(4)
    gaps.to_csv(REPORTS_DIR / "test_pr_auc_gaps.csv", index=False)
    print("\n" + gaps.to_string(index=False))

    calibration = pd.concat([
        calibration_table("simple_rule", actual, p_rule),
        calibration_table("logistic", actual, p_logistic),
        calibration_table("lightgbm", actual, p_lightgbm),
    ]).round(4)
    calibration.to_csv(REPORTS_DIR / "test_calibration.csv", index=False)
    print("\n" + calibration.to_string(index=False))

    coefficients = pd.DataFrame({
        "feature": FEATURES, "coefficient": logistic[-1].coef_[0].round(4),
    }).sort_values("coefficient")
    coefficients.to_csv(REPORTS_DIR / "logistic_coefficients.csv", index=False)
    print("\n" + coefficients.to_string(index=False))

    joblib.dump(logistic, MODEL_PATH)


if __name__ == "__main__":
    main()
