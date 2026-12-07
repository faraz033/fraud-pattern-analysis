CREATE OR REPLACE VIEW v_txn_flags AS
WITH w AS (
  SELECT f.*,
    COUNT(*) OVER (PARTITION BY card_key ORDER BY txn_time
                   RANGE BETWEEN INTERVAL '1' HOUR PRECEDING AND CURRENT ROW) AS txns_last_hour,
    COUNT(*) OVER (PARTITION BY card_key ORDER BY txn_time, trans_num
                   ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING) AS prior_n,
    AVG(amt) OVER (PARTITION BY card_key ORDER BY txn_time, trans_num
                   ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING) AS prior_avg
  FROM fact_txn f
), r AS (
  SELECT w.*,
    CASE WHEN txns_last_hour >= 4 THEN 1 ELSE 0 END AS flag_velocity,
    CASE WHEN prior_n >= 10 AND amt > 5 * prior_avg THEN 1 ELSE 0 END AS flag_amount,
    CASE WHEN TO_NUMBER(TO_CHAR(txn_time,'HH24')) >= 22
           OR TO_NUMBER(TO_CHAR(txn_time,'HH24')) < 4 THEN 1 ELSE 0 END AS flag_night
  FROM w
)
SELECT r.*, CASE WHEN flag_velocity + flag_amount + flag_night >= 2 THEN 1 ELSE 0 END AS flagged
FROM r;

CREATE OR REPLACE VIEW v_rule_scores AS
SELECT rule_name,
       SUM(flag) AS flagged,
       SUM(flag * is_fraud) AS true_positives,
       ROUND(NVL(SUM(flag * is_fraud) / NULLIF(SUM(flag),0), 0), 4) AS precision_score,
       ROUND(NVL(SUM(flag * is_fraud) / NULLIF(SUM(is_fraud),0), 0), 4) AS recall_score
FROM v_txn_flags
UNPIVOT (flag FOR rule_name IN (flag_velocity AS 'flag_velocity', flag_amount AS 'flag_amount',
                                flag_night AS 'flag_night', flagged AS 'flagged'))
GROUP BY rule_name;
