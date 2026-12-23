"""Choose model settings using the train and validation windows only.

The test window is never loaded here.
Run: python src/tune.py
"""
import duckdb
import pandas as pd
from sklearn.metrics import average_precision_score, log_loss

from config import DB_PATH, REPORTS_DIR
from models import make_lightgbm, make_logistic
from features import FEATURES


def main():
    with duckdb.connect(str(DB_PATH), read_only=True) as db:
        data = db.sql("SELECT * FROM features WHERE split IN ('train', 'validation')").df()
    train = data[data["split"] == "train"]
    valid = data[data["split"] == "validation"]

    candidates = [("logistic", {"C": c}, make_logistic(C=c)) for c in [0.01, 0.1, 1, 10]]
    for leaves in [4, 8, 16]:
        for trees in [100, 200, 400]:
            settings = {"num_leaves": leaves, "n_estimators": trees}
            candidates.append(("lightgbm", settings, make_lightgbm(**settings)))

    rows = []
    for name, settings, model in candidates:
        model.fit(train[FEATURES], train["churned"])
        probability = model.predict_proba(valid[FEATURES])[:, 1]
        rows.append({
            "model": name,
            "settings": str(settings),
            "pr_auc": average_precision_score(valid["churned"], probability),
            "log_loss": log_loss(valid["churned"], probability),
        })
    rows.append({
        "model": "recency_only",
        "settings": "rank by days since last order",
        "pr_auc": average_precision_score(valid["churned"], valid["recency_days"]),
    })
    table = pd.DataFrame(rows).sort_values("pr_auc", ascending=False).round(4)
    table.to_csv(REPORTS_DIR / "tuning_validation.csv", index=False)
    print(table.to_string(index=False))


if __name__ == "__main__":
    main()
