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
