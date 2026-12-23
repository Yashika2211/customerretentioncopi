"""Download the UCI Online Retail II workbook.

Run: python src/download.py
"""
import urllib.request
import zipfile

from config import RAW_DIR, RAW_XLSX

URL = "https://archive.ics.uci.edu/static/public/502/online+retail+ii.zip"


def main():
    if RAW_XLSX.exists():
        print(f"Already downloaded: {RAW_XLSX}")
        return

    RAW_DIR.mkdir(parents=True, exist_ok=True)
    zip_path = RAW_DIR / "online_retail_ii.zip"
    try:
        if not zip_path.exists():
            print("Downloading about 45 MB from UCI...")
            urllib.request.urlretrieve(URL, zip_path)
        with zipfile.ZipFile(zip_path) as archive:
            archive.extract(RAW_XLSX.name, RAW_DIR)
    except Exception as error:
        raise SystemExit(
            f"Download failed: {error}\n"
            "Get the file by hand from https://archive.ics.uci.edu/dataset/502/online+retail+ii\n"
            f"and put online_retail_II.xlsx here: {RAW_XLSX}"
        )
    print(f"Saved {RAW_XLSX}")


if __name__ == "__main__":
    main()
