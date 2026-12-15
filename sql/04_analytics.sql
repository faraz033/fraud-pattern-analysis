-- Analytical queries on top of the Oracle star schema and rule views (run after sql/02_views.sql)

-- 1. Fraud and flagged counts by merchant category
SELECT m.category,
       COUNT(*) AS total_txns,
       SUM(f.is_fraud) AS fraud_txns,
       ROUND(100 * SUM(f.is_fraud) / COUNT(*), 2) AS fraud_rate_pct,
       SUM(f.flagged) AS flagged_txns,
       SUM(f.flagged * f.is_fraud) AS true_positives
FROM v_txn_flags f
JOIN dim_merchant m ON m.merchant_key = f.merchant_key
GROUP BY m.category
ORDER BY fraud_txns DESC;

-- 2. Fraud distribution by hour of day (highlights 22:00-03:59 midnight window)
SELECT TO_NUMBER(TO_CHAR(txn_time, 'HH24')) AS txn_hour,
       COUNT(*) AS total_txns,
       SUM(is_fraud) AS fraud_txns,
       SUM(flagged) AS flagged_txns,
       ROUND(100 * SUM(is_fraud) / COUNT(*), 2) AS fraud_rate_pct
FROM v_txn_flags
GROUP BY TO_NUMBER(TO_CHAR(txn_time, 'HH24'))
ORDER BY txn_hour;

-- 3. Fraud and flagged counts by cardholder state (top 15 by fraud count)
SELECT c.state,
       COUNT(*) AS total_txns,
       SUM(f.is_fraud) AS fraud_txns,
       SUM(f.flagged) AS flagged_txns,
       SUM(f.flagged * f.is_fraud) AS true_positives
FROM v_txn_flags f
JOIN dim_card c ON c.card_key = f.card_key
GROUP BY c.state
ORDER BY fraud_txns DESC
FETCH FIRST 15 ROWS ONLY;

-- 4. Sample of highest-amount flagged transactions with dimension context
SELECT f.trans_num,
       TO_CHAR(f.txn_time, 'YYYY-MM-DD HH24:MI:SS') AS txn_time,
       c.card_last4,
       c.state,
       m.merchant_name,
       m.category,
       f.amt,
       f.txns_last_hour,
       ROUND(f.prior_avg, 2) AS prior_avg,
       f.flag_velocity,
       f.flag_amount,
       f.flag_night,
       f.is_fraud
FROM v_txn_flags f
JOIN dim_card c ON c.card_key = f.card_key
JOIN dim_merchant m ON m.merchant_key = f.merchant_key
WHERE f.flagged = 1
ORDER BY f.amt DESC
FETCH FIRST 25 ROWS ONLY;
