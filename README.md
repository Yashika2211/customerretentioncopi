# Customer Retention Copilot

Finds which customers of a UK online retailer are likely to stop buying, and how much revenue is at risk.

**Status:** Phase 1 of 5 is done (cleaning and customer segments).

## Data

[UCI Online Retail II](https://archive.ics.uci.edu/dataset/502/online+retail+ii): 1,067,371 rows, 1 Dec 2009 to 9 Dec 2011. The data is downloaded by a script and is not stored in this repo.

## Setup

Needs Python 3.11.

```bash
python3.11 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
git config core.hooksPath .githooks   # blocks commits that contain an API key

python src/download.py    # get the workbook
python src/load_raw.py    # Excel to Parquet
python src/clean.py       # clean, segment, save reports
python src/charts.py      # draw the charts
pytest
```

## Phase 1 results

Each row is counted once, under the first rule that removes it.

| Rule | Rows removed | % of raw |
|---|---:|---:|
| Same rows in both Excel sheets | 22,523 | 2.11 |
| Exact duplicates | 11,812 | 1.11 |
| Missing customer ID | 235,151 | 22.03 |
| Cancellations | 18,390 | 1.72 |
| Zero or negative quantity | 0 | 0.00 |
| Zero or negative price | 70 | 0.01 |
| Not a product (postage, fees, adjustments) | 2,829 | 0.27 |
| **Kept** | **776,596** | **72.76** |

The kept rows cover 5,852 customers, 36,594 orders and £17.07M of purchases.

![Monthly revenue](reports/monthly_revenue.png)

![Segments](reports/segments.png)

## Limitations so far

- About 13% of product revenue has no customer ID and is left out.
- Orders that were later cancelled in full still count towards recency and frequency.
- Identical lines on one invoice are treated as errors, but a few may be real.

See [docs/interview_notes.md](docs/interview_notes.md) for the reasons behind each choice.
