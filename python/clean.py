"""Clean the raw CSV, build star-schema CSVs, apply fraud rules, write a data-quality report.
Usage: python python/clean.py data/raw/fraudTrain.csv [--cards 200]"""
import argparse
from pathlib import Path
import numpy as np
import pandas as pd

ap = argparse.ArgumentParser()
ap.add_argument("csv")
ap.add_argument("--cards", type=int, help="keep N random cards (full history of each)")
args = ap.parse_args()
out = Path("data/clean"); out.mkdir(parents=True, exist_ok=True)

df = pd.read_csv(args.csv, dtype={"cc_num": str, "trans_num": str})
report = {"raw_rows": len(df)}

need = ["trans_num", "trans_date_trans_time", "cc_num", "merchant", "category", "amt", "is_fraud"]
missing = [c for c in need + ["gender", "city", "state", "job"] if c not in df.columns]
if missing:
    raise SystemExit(f"Missing columns: {missing}")

df["txn_time"] = pd.to_datetime(df["trans_date_trans_time"], errors="coerce")
df["amt"] = pd.to_numeric(df["amt"], errors="coerce").round(2)

bad = df[need].isna().any(axis=1) | df["txn_time"].isna()
report["rows_missing_or_bad_values"] = int(bad.sum()); df = df[~bad]
dup = df.duplicated("trans_num")
report["duplicate_transactions"] = int(dup.sum()); df = df[~dup]
neg = df["amt"] <= 0
report["non_positive_amounts"] = int(neg.sum()); df = df[~neg]

if args.cards:
    cards = pd.Series(df["cc_num"].unique())
    keep = cards.sample(min(args.cards, len(cards)), random_state=42)
    df = df[df["cc_num"].isin(keep)]
    report["sampled_cards"] = len(keep)

df = df.sort_values(["cc_num", "txn_time", "trans_num"]).reset_index(drop=True)

# Dimensions (names, street and date of birth are deliberately left out)
df["card_key"] = df.groupby("cc_num").ngroup() + 1
df["merchant_key"] = df.groupby(["merchant", "category"]).ngroup() + 1
df["date_key"] = df["txn_time"].dt.strftime("%Y%m%d").astype(int)

dim_card = df.drop_duplicates("card_key")[["card_key", "cc_num", "gender", "city", "state", "job"]].copy()
dim_card["cc_num"] = dim_card["cc_num"].str[-4:]
dim_card = dim_card.rename(columns={"cc_num": "card_last4"})
dim_merchant = df.drop_duplicates("merchant_key")[["merchant_key", "merchant", "category"]]
dim_merchant = dim_merchant.rename(columns={"merchant": "merchant_name"})
d = df["txn_time"].dt.normalize().drop_duplicates().sort_values()
dim_date = pd.DataFrame({"date_key": d.dt.strftime("%Y%m%d").astype(int), "full_date": d.dt.strftime("%Y-%m-%d"),
                         "year_no": d.dt.year, "month_no": d.dt.month, "day_name": d.dt.day_name()})

# Rules: must mirror sql/02_views.sql so the two can be cross-checked
g = df.groupby("card_key", sort=False)
velocity = np.zeros(len(df), dtype=int)
for _, idx in g.indices.items():
    t = df["txn_time"].values[idx]
    lo = np.searchsorted(t, t - np.timedelta64(1, "h"), side="left")
    hi = np.searchsorted(t, t, side="right")
    velocity[idx] = hi - lo
prior_n = g.cumcount()
prior_avg = (g["amt"].cumsum() - df["amt"]) / prior_n.replace(0, np.nan)
hour = df["txn_time"].dt.hour

df["flag_velocity"] = (velocity >= 4).astype(int)
df["flag_amount"] = ((prior_n >= 10) & (df["amt"] > 5 * prior_avg)).astype(int)
df["flag_night"] = ((hour >= 22) | (hour < 4)).astype(int)
flags = df[["flag_velocity", "flag_amount", "flag_night"]]
df["flagged"] = (flags.sum(axis=1) >= 2).astype(int)

def score(col):
    tp = int(((df[col] == 1) & (df["is_fraud"] == 1)).sum())
    n, f = int(df[col].sum()), int(df["is_fraud"].sum())
    return {"rule": col, "flagged": n, "true_positives": tp,
            "precision": round(tp / n, 4) if n else 0, "recall": round(tp / f, 4) if f else 0}

fact = df[["trans_num", "card_key", "merchant_key", "date_key", "txn_time", "amt", "is_fraud"]].copy()
fact["txn_time"] = fact["txn_time"].dt.strftime("%Y-%m-%d %H:%M:%S")

for name, t in [("dim_card", dim_card), ("dim_merchant", dim_merchant), ("dim_date", dim_date), ("fact_txn", fact)]:
    t.to_csv(out / f"{name}.csv", index=False)

report.update(clean_rows=len(df), total_amount=round(float(df["amt"].sum()), 2), fraud_rows=int(df["is_fraud"].sum()))
pd.Series(report, dtype=object).to_csv(out / "data_quality_report.csv", header=["value"], index_label="check")
scores = pd.DataFrame([score(c) for c in ["flag_velocity", "flag_amount", "flag_night", "flagged"]])
scores.to_csv(out / "python_rule_scores.csv", index=False)
print(report); print(scores.to_string(index=False))
