"""Checks on the real cleaned data. Run load_raw.py and clean.py first."""
import duckdb
import pandas as pd
import pytest

from config import DB_PATH, RAW_PARQUET


@pytest.fixture(scope="module")
def db():
    if not DB_PATH.exists():
        pytest.skip("Run src/clean.py first")
    with duckdb.connect(str(DB_PATH), read_only=True) as connection:
        yield connection


def one(db, query):
    return db.execute(query).fetchone()[0]


def test_every_raw_row_is_labelled_once(db):
    assert one(db, "SELECT count(*) FROM raw") == one(db, "SELECT count(*) FROM labelled")


def test_purchases_follow_the_rules(db):
    bad_rows = one(db, """
        SELECT count(*) FROM purchases
        WHERE invoice LIKE 'C%' OR customer_id IS NULL OR quantity <= 0 OR price <= 0
    """)
    assert bad_rows == 0


def test_no_duplicates_remain(db):
    assert one(db, "SELECT count(*) FROM purchases") == one(
        db, """SELECT count(*) FROM (
            SELECT DISTINCT * EXCLUDE (source_sheet) FROM labelled WHERE removed_by IS NULL)"""
    )


def test_sheet_overlap_is_an_exact_copy(db):
    """The rows dropped as overlap must all exist in the newer sheet."""
    assert one(db, """
        SELECT count(*) FROM (
            SELECT * EXCLUDE (source_sheet) FROM raw
            WHERE source_sheet = 'Year 2009-2010' AND invoice_ts >= '2010-12-01'
            EXCEPT ALL
            SELECT * EXCLUDE (source_sheet) FROM raw WHERE source_sheet = 'Year 2010-2011')
    """) == 0


def test_returns_are_positive_values(db):
    assert one(db, "SELECT count(*) FROM returns WHERE quantity <= 0 OR returned_value <= 0") == 0


def test_every_customer_has_one_segment(db):
    assert one(db, "SELECT count(DISTINCT customer_id) FROM purchases") == one(
        db, "SELECT count(*) FROM customer_segments WHERE segment IS NOT NULL"
    )


def test_tied_customers_get_the_same_score(db):
    assert one(db, """
        SELECT count(*) FROM (
            SELECT orders FROM customer_segments GROUP BY orders HAVING count(DISTINCT f_score) > 1)
    """) == 0


def test_pandas_gets_the_same_answer(db):
    """Redo the cleaning in pandas, a separate route to the same row count and revenue."""
    raw = pd.read_parquet(RAW_PARQUET)
    rows = raw.drop(columns="source_sheet").drop_duplicates()
    codes = rows["stock_code"].str.upper()
    not_products = ["POST", "DOT", "C2", "C3", "M", "D", "S", "B", "ADJUST", "ADJUST2",
                    "BANK CHARGES", "AMAZONFEE", "CRUK", "TEST001", "TEST002"]
    rows = rows[
        rows["customer_id"].notna()
        & ~rows["invoice"].str.startswith("C")
        & (rows["quantity"] > 0)
        & (rows["price"] > 0)
        & ~codes.isin(not_products)
        & ~codes.str.startswith("GIFT")
    ]
    sql_rows, sql_revenue = db.execute("SELECT count(*), sum(revenue) FROM purchases").fetchone()
    assert len(rows) == sql_rows
    assert (rows["quantity"] * rows["price"]).sum() == pytest.approx(sql_revenue)
