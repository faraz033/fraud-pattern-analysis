"""Unit tests for data cleaning, fraud rules, and edge cases (duplicates, class imbalance, midnight).
Run: python -m unittest python/test_rules.py -v"""
import sys
import unittest
from pathlib import Path
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from clean import apply_rules, clean_dataframe, score_all_rules, score_rule


def _make_rows(specs: list[dict]) -> pd.DataFrame:
    """Build a minimal valid raw transaction DataFrame from partial row overrides."""
    base = {
        "trans_num": "tx0",
        "trans_date_trans_time": "2020-01-01 12:00:00",
        "cc_num": "1111222233334444",
        "merchant": "fraud_Shop",
        "category": "grocery_pos",
        "amt": 50.0,
        "is_fraud": 0,
        "gender": "M",
        "city": "Austin",
        "state": "TX",
        "job": "Engineer",
    }
    rows = []
    for i, s in enumerate(specs):
        row = {**base, "trans_num": f"tx{i}", **s}
        rows.append(row)
    return pd.DataFrame(rows)


class FraudRulesTests(unittest.TestCase):
    def test_duplicate_bad_and_non_positive_rows_removed(self):
        raw = _make_rows([
            {"trans_num": "t1", "amt": 25.00},
            {"trans_num": "t1", "amt": 25.00},  # duplicate trans_num
            {"trans_num": "t2", "amt": 0.00},   # non-positive amount
            {"trans_num": "t3", "amt": -10.0},  # negative amount
            {"trans_num": "t4", "trans_date_trans_time": "bad-date"},  # bad timestamp
            {"trans_num": "t5", "amt": 40.00},
        ])
        cleaned, report = clean_dataframe(raw)
        self.assertEqual(report["raw_rows"], 6)
        self.assertEqual(report["rows_missing_or_bad_values"], 1)
        self.assertEqual(report["duplicate_transactions"], 1)
        self.assertEqual(report["non_positive_amounts"], 2)
        self.assertEqual(len(cleaned), 2)
        self.assertListEqual(cleaned["trans_num"].tolist(), ["t1", "t5"])

    def test_midnight_velocity_window_across_date_boundary(self):
        # 4 txns within 1 hour spanning midnight -> m4 is flagged; m5 at 00:46 has only 3 in [23:46, 00:46]
        raw = _make_rows([
            {"trans_num": "m1", "trans_date_trans_time": "2020-01-01 23:30:00"},
            {"trans_num": "m2", "trans_date_trans_time": "2020-01-01 23:45:00"},
            {"trans_num": "m3", "trans_date_trans_time": "2020-01-01 23:55:00"},
            {"trans_num": "m4", "trans_date_trans_time": "2020-01-02 00:15:00"},
            {"trans_num": "m5", "trans_date_trans_time": "2020-01-02 00:46:00"},
        ])
        df, _ = clean_dataframe(raw)
        df = apply_rules(df).set_index("trans_num")
        self.assertEqual(df.loc["m3", "flag_velocity"], 0)
        self.assertEqual(df.loc["m4", "flag_velocity"], 1)
        self.assertEqual(df.loc["m5", "flag_velocity"], 0)

    def test_night_rule_boundaries(self):
        raw = _make_rows([
            {"trans_num": "n1", "trans_date_trans_time": "2020-01-01 21:59:59"},
            {"trans_num": "n2", "trans_date_trans_time": "2020-01-01 22:00:00"},
            {"trans_num": "n3", "trans_date_trans_time": "2020-01-01 23:59:59"},
            {"trans_num": "n4", "trans_date_trans_time": "2020-01-02 00:00:00"},
            {"trans_num": "n5", "trans_date_trans_time": "2020-01-02 03:59:59"},
            {"trans_num": "n6", "trans_date_trans_time": "2020-01-02 04:00:00"},
        ])
        df, _ = clean_dataframe(raw)
        df = apply_rules(df).set_index("trans_num")
        self.assertEqual(df.loc["n1", "flag_night"], 0)
        self.assertEqual(df.loc["n2", "flag_night"], 1)
        self.assertEqual(df.loc["n3", "flag_night"], 1)
        self.assertEqual(df.loc["n4", "flag_night"], 1)
        self.assertEqual(df.loc["n5", "flag_night"], 1)
        self.assertEqual(df.loc["n6", "flag_night"], 0)

    def test_amount_spike_requires_ten_prior_txns_and_combined_flag(self):
        # 9 prior $10 txns + a $100 txn (not flagged: <10 prior), then 11th txn $100 at 23:00 (flagged)
        specs = [
            {"trans_num": f"a{i}", "trans_date_trans_time": f"2020-01-01 10:{i:02d}:00", "amt": 10.0}
            for i in range(9)
        ]
        specs.append({"trans_num": "a9", "trans_date_trans_time": "2020-01-01 10:30:00", "amt": 100.0})
        # Prior avg before a10 = (9*10 + 100)/10 = 19.0; 100 > 5 * 19.0 = 95.0
        specs.append({"trans_num": "a10", "trans_date_trans_time": "2020-01-01 23:00:00", "amt": 100.0, "is_fraud": 1})
        df, _ = clean_dataframe(_make_rows(specs))
        df = apply_rules(df).set_index("trans_num")
        self.assertEqual(df.loc["a9", "flag_amount"], 0)
        self.assertEqual(df.loc["a10", "flag_amount"], 1)
        self.assertEqual(df.loc["a10", "flag_night"], 1)
        self.assertEqual(df.loc["a10", "flagged"], 1)

    def test_imbalanced_precision_and_recall_scoring(self):
        # 100 genuine, 2 fraud; 1 TP, 1 FP, 1 FN -> precision=0.5, recall=0.5
        df = pd.DataFrame({
            "flag_velocity": [1, 1] + [0] * 100,
            "flag_amount": [0] * 102,
            "flag_night": [0] * 102,
            "flagged": [1, 1] + [0] * 100,
            "is_fraud": [1, 0, 1] + [0] * 99,
        })
        res = score_rule(df, "flagged")
        self.assertEqual(res["flagged"], 2)
        self.assertEqual(res["true_positives"], 1)
        self.assertEqual(res["precision"], 0.5)
        self.assertEqual(res["recall"], 0.5)

        # Zero-division safe when nothing is flagged or no fraud exists
        empty_scores = score_all_rules(pd.DataFrame({
            "flag_velocity": [0, 0],
            "flag_amount": [0, 0],
            "flag_night": [0, 0],
            "flagged": [0, 0],
            "is_fraud": [0, 0],
        }))
        self.assertTrue((empty_scores["precision"] == 0).all())
        self.assertTrue((empty_scores["recall"] == 0).all())


if __name__ == "__main__":
    unittest.main()
