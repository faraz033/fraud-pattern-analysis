-- Compare with data/clean/data_quality_report.csv and python_rule_scores.csv
SELECT COUNT(*) AS clean_rows, SUM(amt) AS total_amount, SUM(is_fraud) AS fraud_rows FROM fact_txn;
SELECT * FROM v_rule_scores ORDER BY rule_name;
