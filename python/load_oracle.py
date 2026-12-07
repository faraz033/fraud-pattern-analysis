"""Load data/clean/*.csv into Oracle (run sql/01_schema.sql first).
Set ORA_USER, ORA_PASSWORD and optionally ORA_DSN (default localhost/XEPDB1)."""
import os
from datetime import datetime
import oracledb
import pandas as pd

con = oracledb.connect(user=os.environ["ORA_USER"], password=os.environ["ORA_PASSWORD"],
                       dsn=os.getenv("ORA_DSN", "localhost/XEPDB1"))
cur = con.cursor()
for table in ["dim_card", "dim_merchant", "dim_date", "fact_txn"]:  # parents first
    df = pd.read_csv(f"data/clean/{table}.csv", dtype={"card_last4": str})
    rows = df.astype(object).where(df.notna(), None).values.tolist()
    for col, fmt in [("full_date", "%Y-%m-%d"), ("txn_time", "%Y-%m-%d %H:%M:%S")]:
        if col in df.columns:
            i = df.columns.get_loc(col)
            for r in rows:
                r[i] = datetime.strptime(r[i], fmt)
    sql = f"INSERT INTO {table} ({','.join(df.columns)}) VALUES ({','.join(f':{i+1}' for i in range(len(df.columns)))})"
    for start in range(0, len(rows), 10000):
        cur.executemany(sql, rows[start:start + 10000])
    print(table, len(rows))
con.commit()
con.close()
