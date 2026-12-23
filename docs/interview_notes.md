# Interview notes

Short answers to "why did you do it this way?", phase by phase.

## Phase 1: cleaning and segments

**Why DuckDB?** It runs SQL on a file on my laptop with no server. The data fits on one machine, so Spark would add work without adding value.

**How does the cleaning work?** One SQL `CASE` gives each raw row a label: the first rule that removes it. A row can break several rules, but it is counted once, so the counts add up to the raw total.

**Why does the rule order matter?** Earlier rules take the credit. For example, "zero or negative quantity" removes 0 rows because every such row was already caught by an earlier rule, such as missing customer ID or cancellation.

**What was the surprise in the data?** The two Excel sheets both contain 1-9 December 2010. Joining them without checking counts 22,523 rows twice. I tested that the copied rows match exactly.

**Could an "exact duplicate" be a real repeat purchase?** Yes. The data has no line number, so I cannot tell. I assume identical lines on one invoice, with the same timestamp, are recording errors.

**Why drop rows with no customer ID?** Churn is about whether a person comes back, so I need to know who bought. These rows hold about 13% of product revenue, so my totals understate the company's sales.

**Why keep cancellations in a separate table?** They are not purchases, but they reduce what a customer really spent. I subtract them to get net spend.

**Why remove postage, fees and manual entries?** They are not products. Some are single adjustments of about £10,000, which would make a customer look far more valuable than they are.

**What is RFM?** Recency (days since last order), Frequency (number of orders), Monetary (net spend). Each is scored 1 to 5 by rank.

**Why not NTILE for the scores?** Many customers have the same number of orders. NTILE can give tied customers different scores. `percent_rank` always gives ties the same score.

**Known weakness:** an order that was later cancelled in full still counts as an order and as activity. Customer 16446 bought £168,470 of one item and returned it, so their net spend is only £2.90. Net spend handles this, but recency and frequency do not.

## Phase 2: churn prediction

**How did you avoid leakage?** Features use only the 365 days before a cutoff date. The label uses the 90 days after it. The training and validation outcomes finish before the test cutoff. One test deletes everything after the cutoff, rebuilds the features and checks that nothing changed.

**Why not a random train/test split?** The same customer and season could land on both sides, which makes results look better than they would be in real use. Splitting by time copies real use: learn from the past, predict the future.

**Which model did you choose, and when?** Logistic regression. On the validation window it tied with LightGBM (PR-AUC 0.853 for both), so I chose the simpler one before looking at the test window.

**Why didn't LightGBM win?** There are about 4,300 customers per window and ten features, mostly with steady one-way effects. There is little extra pattern for a tree model to find.

**Why PR-AUC?** It measures how well the model ranks churners across all thresholds. Its baseline is the churn rate, so 0.72 on the test window should be compared with 0.49, not with 0.5 by habit.

**What went wrong?** Both models predict about 67% churn on the test window, but 49% really churned. The test window covers autumn, when customers come back for Christmas stock. The fitting windows had 63-69% churn. The ranking still works; the probabilities are too high.

**Why didn't you fix the calibration?** Fixing it using the test window would make the test result meaningless. The honest fix is more years of data, so the model can learn the season.

**What is precision and recall here?** Precision: of the customers I flagged, how many left. Recall: of the customers who left, how many I flagged.

**Is the model worth it over a simple rule?** For ranking, yes, by a modest amount. If we contact the same 2,403 customers, the model finds 1,622 churners and the rule finds 1,532.

**How is revenue at risk calculated?** Churn probability x expected spend in the next 90 days. Expected spend is net spend in the past 365 days x 90/365.

**What does that assume?**
- Next quarter looks like an average quarter of the past year, with no season.
- A customer who churns would otherwise have spent their usual amount.
- Customers who joined recently are underestimated, because their spend is spread over a full year.
- It is revenue, not profit, and it does not say how much a campaign could save.

**How good is that estimate?** On the test window I estimated £607k at risk. The customers who really left had expected spend of £381k, so the estimate was about 59% too high. Use it to rank customers, not as a forecast.

**How do you explain one prediction?** In logistic regression each feature adds or subtracts from the score. Related features overlap (orders, spend and recency move together), so I add them up in groups and show the group that pushes hardest. These are reasons for the prediction, not proven causes of churn.
