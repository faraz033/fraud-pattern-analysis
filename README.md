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
- Charts: fraud by category, by hour, monthly trend
- Table: flagged transactions
- Slicers: month, category, state; drill-down: year > month > day

## Test cases
Duplicate `trans_num`, imbalanced classes, transactions around midnight.
