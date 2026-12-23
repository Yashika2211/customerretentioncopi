"""Copy both Excel sheets into one Parquet file, without changing any values.

Excel is slow to read and Parquet is fast (under a second), so we
convert once and use the Parquet file from then on.

Run: python src/load_raw.py
"""
import pandas as pd

from config import PROCESSED_DIR, RAW_PARQUET, RAW_XLSX

COLUMN_NAMES = {
    "Invoice": "invoice",
    "StockCode": "stock_code",
    "Description": "description",
    "Quantity": "quantity",
    "InvoiceDate": "invoice_ts",
    "Price": "price",
    "Customer ID": "customer_id",
    "Country": "country",
}


def main():
    # sheet_name=None reads every sheet into a dictionary {sheet name: table}
    sheets = pd.read_excel(
        RAW_XLSX,
        sheet_name=None,
        engine="calamine",  # much faster than the default Excel reader
        # Codes mix numbers and letters (85048, 79323P), so read them as text.
        dtype={"Invoice": "string", "StockCode": "string", "Description": "string"},
    )
    tables = []
    for sheet_name, table in sheets.items():
        table = table.rename(columns=COLUMN_NAMES)
        table["source_sheet"] = sheet_name
        table["customer_id"] = table["customer_id"].astype("Int64")
        print(f"{sheet_name}: {len(table):,} rows")
        tables.append(table)

    raw = pd.concat(tables, ignore_index=True)
    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    raw.to_parquet(RAW_PARQUET, index=False)
    print(f"Total: {len(raw):,} rows saved to {RAW_PARQUET.name}")


if __name__ == "__main__":
    main()
