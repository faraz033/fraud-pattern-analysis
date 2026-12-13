# Credit Card Transaction and Fraud Pattern Analysis

## Problem statement
Fraud is a very small share of card transactions. Flag suspicious ones with explainable rules and
measure how well the rules match the labelled fraud.

## KPIs
| KPI | Definition |
|---|---|
| Transactions / amount | count and sum of clean transactions |
| Fraud rate | fraud transactions / all transactions |
| Flagged count | transactions matching at least 2 rules |
| Precision | flagged and fraud / flagged |
| Recall | flagged and fraud / all fraud |

## Rules
| Rule | Logic |
|---|---|
| Velocity | 4+ transactions on one card within 1 hour (including the current one) |
| Amount | over 5x the card's earlier average, with 10+ earlier transactions |
| Night | 22:00 to 03:59 |

Thresholds are starting points. Tune them on fraudTrain.csv, then report scores on fraudTest.csv.

## Star schema
```mermaid
erDiagram
  DIM_CARD ||--o{ FACT_TXN : card_key
  DIM_MERCHANT ||--o{ FACT_TXN : merchant_key
  DIM_DATE ||--o{ FACT_TXN : date_key
```

## Run
1. `pip install pandas numpy oracledb`
2. Put the Kaggle CSV in `data/raw/`
3. `python python/clean.py data/raw/fraudTrain.csv --cards 200`
4. Run `sql/01_schema.sql` in SQL Developer
5. Set `ORA_USER`, `ORA_PASSWORD`, `ORA_DSN`, then `python python/load_oracle.py`
6. Run `sql/02_views.sql`, then `sql/03_checks.sql`

## Power BI
Import `v_txn_flags` and the three dimensions; relate them on the `*_key` columns.
- Cards: transactions, fraud rate, flagged, precision, recall
- Charts: fraud by category, by hour, daily trend.- Table: flagged transactions
- Slicers: month, category, state; drill-down: year > month > day

## Test cases
Duplicate `trans_num`, imbalanced classes, transactions around midnight.

## Data quality
1,296,675 raw rows. 0 missing or bad values, 0 duplicate transactions, 0 non-positive amounts. Reports are in `reports/`.

## Results

Data: simulated card transactions (Kaggle, kartik2112). 200 cards sampled, 255,648 transactions, 1,573 fraud (0.62%). No nulls, duplicates or non-positive amounts found.

| Rule | Flagged | True positives | Precision | Recall |
|---|---|---|---|---|
| Velocity (4+ in 1 hour) | 795 | 77 | 9.7% | 4.9% |
| Amount (5x card average) | 4,581 | 814 | 17.8% | 51.8% |
| Night (22:00-03:59) | 60,177 | 1,340 | 2.2% | 85.2% |
| Combined (2 of 3 rules) | 1,738 | 722 | 41.5% | 45.9% |

Python and Oracle give identical counts and scores.

![Oracle checks](screenshots/oracle_checks.png)
![Dashboard](screenshots/dashboard.png)

## Insights
- Fraud is rare (0.62%), so accuracy alone is misleading. Precision and recall are reported instead.
- Fraud peaks at 22:00-23:00 and between 00:00 and 03:00. The Night rule catches 85% of fraud but flags many genuine transactions.
- Requiring two rules together raises precision to 41.5% while keeping recall at 45.9%.
- grocery_pos, shopping_net and misc_net have the most fraud cases by count.

## Limitations
- Rules use fixed thresholds, tuned on the training file only.
- Results are from a 200-card sample of simulated data, not real transactions.
- Velocity is weak in this dataset; thresholds could be tuned further.