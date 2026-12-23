"""Paths used by every script, kept in one place."""
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RAW_DIR = ROOT / "data" / "raw"
PROCESSED_DIR = ROOT / "data" / "processed"
SQL_DIR = ROOT / "sql"
REPORTS_DIR = ROOT / "reports"

MODEL_PATH = PROCESSED_DIR / "churn_model.joblib"
RAW_XLSX = RAW_DIR / "online_retail_II.xlsx"
RAW_PARQUET = PROCESSED_DIR / "raw.parquet"
DB_PATH = PROCESSED_DIR / "retail.duckdb"
