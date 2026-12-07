CREATE TABLE dim_card (
  card_key NUMBER PRIMARY KEY, card_last4 VARCHAR2(4), gender VARCHAR2(10),
  city VARCHAR2(100), state VARCHAR2(10), job VARCHAR2(200));
CREATE TABLE dim_merchant (
  merchant_key NUMBER PRIMARY KEY, merchant_name VARCHAR2(200) NOT NULL, category VARCHAR2(50) NOT NULL);
CREATE TABLE dim_date (
  date_key NUMBER PRIMARY KEY, full_date DATE NOT NULL, year_no NUMBER, month_no NUMBER, day_name VARCHAR2(10));
CREATE TABLE fact_txn (
  trans_num VARCHAR2(64) PRIMARY KEY,
  card_key NUMBER NOT NULL REFERENCES dim_card,
  merchant_key NUMBER NOT NULL REFERENCES dim_merchant,
  date_key NUMBER NOT NULL REFERENCES dim_date,
  txn_time DATE NOT NULL,
  amt NUMBER(12,2) NOT NULL CHECK (amt > 0),
  is_fraud NUMBER(1) NOT NULL CHECK (is_fraud IN (0,1)));
CREATE INDEX ix_txn_card_time ON fact_txn (card_key, txn_time);
