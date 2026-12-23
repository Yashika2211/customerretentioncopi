"""Draw the Phase 1 charts from the saved report CSVs.

Run: python src/charts.py
"""
import matplotlib

matplotlib.use("Agg")  # draw to files, no window needed
import matplotlib.pyplot as plt
import pandas as pd

from config import REPORTS_DIR

BLUE, ORANGE = "#257de0", "#f47230"
INK, MUTED = "#191919", "#666666"


def tidy(ax, title):
    ax.set_title(title, loc="left", color=INK, fontsize=12, pad=14)
    ax.tick_params(colors=MUTED, length=0)
    for side in ["top", "right", "left"]:
        ax.spines[side].set_visible(False)
    ax.spines["bottom"].set_color("#dddddd")
    ax.set_axisbelow(True)


def monthly_revenue():
    data = pd.read_csv(REPORTS_DIR / "monthly_report.csv", parse_dates=["month"])
    fig, ax = plt.subplots(figsize=(10, 4))
    ax.bar(data["month"].dt.strftime("%b\n%Y"), data["revenue_gbp"] / 1000, color=BLUE, width=0.7)
    ax.set_xticks(range(0, len(data), 3))
    ax.set_ylabel("Revenue (£ thousand)", color=MUTED)
    ax.grid(axis="y", color="#eeeeee")
    # December 2011 is a part month, so say so inside its bar.
    ax.text(len(data) - 1, 20, "to\n9 Dec", ha="center", va="bottom", fontsize=8, color="white")
    tidy(ax, "Sales peak every autumn (purchases with a customer ID)")
    fig.tight_layout()
    fig.savefig(REPORTS_DIR / "monthly_revenue.png", dpi=150)


def segments():
    data = pd.read_csv(REPORTS_DIR / "segment_report.csv").iloc[::-1]
    rows = range(len(data))
    fig, ax = plt.subplots(figsize=(10, 4.5))
    # The two bars of a pair sit 0.4 apart and are 0.36 tall, which leaves a small gap.
    for offset, column, color, label in [
        (0.2, "pct_customers", BLUE, "% of customers"),
        (-0.2, "pct_spend", ORANGE, "% of net spend"),
    ]:
        bars = ax.barh([r + offset for r in rows], data[column], height=0.36, color=color, label=label)
        ax.bar_label(bars, fmt="%.1f%%", padding=4, color=INK, fontsize=9)
    ax.set_yticks(list(rows), data["segment"])
    ax.set_xticks([])
    ax.legend(frameon=False, loc="lower right", labelcolor=INK)
    tidy(ax, "Share of customers and share of spend, by segment")
    ax.spines["bottom"].set_visible(False)
    fig.tight_layout()
    fig.savefig(REPORTS_DIR / "segments.png", dpi=150)


if __name__ == "__main__":
    monthly_revenue()
    segments()
    print(f"Charts saved in {REPORTS_DIR}")
