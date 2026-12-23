"""Leakage, label and scoring checks. Run features.py, evaluate.py and score.py first."""
import duckdb
import joblib
import numpy as np
import pandas as pd
import pytest

from config import DB_PATH, MODEL_PATH
from features import FEATURES, build_features
from score import group_contributions

TEST_CUTOFF = pd.Timestamp("2011-09-10")


@pytest.fixture(scope="module")
def db():
    if not MODEL_PATH.exists():
        pytest.skip("Run src/evaluate.py and src/score.py first")
    with duckdb.connect(str(DB_PATH), read_only=True) as connection:
        yield connection


@pytest.fixture(scope="module")
def test_rows(db):
    return db.sql("SELECT * FROM features WHERE split = 'test' ORDER BY customer_id").df()


def test_features_do_not_change_when_the_future_is_deleted(db, test_rows):
    """The main leakage test: rebuild features with everything after the cutoff removed."""
    past_purchases = db.sql("SELECT * FROM purchases WHERE invoice_ts < DATE '2011-09-10'").df()
    past_returns = db.sql("SELECT * FROM returns WHERE invoice_ts < DATE '2011-09-10'").df()
    with duckdb.connect() as past_only:
        past_only.execute("CREATE TABLE purchases AS SELECT * FROM past_purchases")
        past_only.execute("CREATE TABLE returns AS SELECT * FROM past_returns")
        build_features(past_only)
        rebuilt = past_only.sql(
            "SELECT * FROM features WHERE split = 'test' ORDER BY customer_id").df()
    assert (rebuilt["customer_id"] == test_rows["customer_id"]).all()
    np.testing.assert_allclose(
        rebuilt[FEATURES].astype(float), test_rows[FEATURES].astype(float))


def test_labels_match_a_pandas_recount(db, test_rows):
    purchases = db.sql("SELECT customer_id, invoice_ts FROM purchases").df()
    window = purchases[(purchases["invoice_ts"] >= TEST_CUTOFF)
                       & (purchases["invoice_ts"] < TEST_CUTOFF + pd.Timedelta(days=90))]
    expected = ~test_rows["customer_id"].isin(window["customer_id"])
    assert (expected.astype(int) == test_rows["churned"]).all()


def test_fitting_labels_end_before_the_test_window(db):
    last = db.execute("""
        SELECT max(cutoff) + 90 FROM snapshots WHERE split IN ('train', 'validation')
    """).fetchone()[0]
    assert pd.Timestamp(last) <= TEST_CUTOFF


def test_label_columns_are_not_features():
    assert not {"churned", "future_spend_90d", "customer_id", "cutoff"} & set(FEATURES)


def test_reasons_add_up_to_the_prediction(test_rows):
    """Contributions plus the intercept must rebuild the model's own probability."""
    model = joblib.load(MODEL_PATH)
    total = group_contributions(model, test_rows).sum(axis=1) + model[-1].intercept_[0]
    np.testing.assert_allclose(1 / (1 + np.exp(-total)), model.predict_proba(test_rows[FEATURES])[:, 1])


def test_predictions_are_valid(db):
    bad = db.execute("""
        SELECT count(*) FROM predictions
        WHERE churn_probability NOT BETWEEN 0 AND 1 OR revenue_at_risk < 0
           OR revenue_at_risk > expected_spend_90d
    """).fetchone()[0]
    assert bad == 0
    assert db.execute("SELECT count(*) FROM predictions").fetchone() == db.execute(
        "SELECT count(*) FROM features WHERE split = 'score'").fetchone()
