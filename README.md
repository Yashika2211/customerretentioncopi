# Customer Retention Copilot

Finds which customers of a UK online retailer are likely to stop buying, and how much revenue is at risk.

**Status:** Phases 1 and 2 of 5 are done (cleaning, segments and churn prediction).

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
python src/features.py    # churn features and labels
python src/tune.py        # choose settings on the validation window
python src/evaluate.py    # measure on the test window
python src/score.py       # revenue at risk and reasons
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

## Phase 2 results

Churn means no purchase in the 90 days from a cutoff date. Models are fitted on earlier windows and tested on 4,306 customers at the 10 Sep 2011 cutoff, where 49.3% churned.

| Model | Precision | Recall | PR-AUC | Brier score (lower is better) |
|---|---:|---:|---:|---:|
| Simple rule: no order in 90 days | 0.638 | 0.722 | 0.660 | 0.255 |
| **Logistic regression (chosen)** | 0.597 | 0.935 | **0.724** | 0.227 |
| LightGBM | 0.595 | 0.945 | 0.719 | **0.225** |

- The models rank customers better than the rule. The PR-AUC gain for logistic regression is 0.064 (95% range 0.047 to 0.079).
- LightGBM and logistic regression are not clearly different, so the simpler model was kept.
- Contacting the same 2,403 customers, logistic regression finds 1,622 churners and the rule finds 1,532.
- **The probabilities are too high on this window:** 67% predicted against 49% actual. The test window is the Christmas season and the fitting windows are not.

![Calibration](reports/calibration.png)

**Revenue at risk** is churn probability x expected 90-day spend (past-year net spend x 90/365). For customers active on 10 Dec 2011 it totals about £548k. On the test window the same method was about 59% too high, so use it to rank customers, not as a forecast.

## Limitations so far

- Two years of data is too short to learn seasonal churn properly.
- The reasons shown for a prediction explain the model. They are not proven causes.

- About 13% of product revenue has no customer ID and is left out.
- Orders that were later cancelled in full still count towards recency and frequency.
- Identical lines on one invoice are treated as errors, but a few may be real.

See [docs/interview_notes.md](docs/interview_notes.md) for the reasons behind each choice.
