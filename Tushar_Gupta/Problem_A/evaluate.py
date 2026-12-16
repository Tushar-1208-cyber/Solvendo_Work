#!/usr/bin/env python3
"""Evaluate matches.csv against sample_key.csv."""

import csv
import sys


def main(matches_path: str, sample_key_path: str):
    sample_a = set()
    gold = set()
    with open(sample_key_path, newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            aid = row["a_record_id"].strip()
            bid = row["b_record_id"].strip()
            sample_a.add(aid)
            if bid:
                gold.add((aid, bid))

    pred = set()
    with open(matches_path, newline="", encoding="utf-8") as f:
        for row in csv.reader(f):
            if len(row) == 2:
                aid, bid = row[0].strip(), row[1].strip()
                if aid in sample_a:
                    pred.add((aid, bid))

    tp = len(pred & gold)
    fp = len(pred - gold)
    fn = len(gold - pred)
    prec = tp / (tp + fp) if (tp + fp) else 0.0
    rec = tp / (tp + fn) if (tp + fn) else 0.0
    f1 = 2 * prec * rec / (prec + rec) if (prec + rec) else 0.0

    print(f"Sample A records : {len(sample_a):,}")
    print(f"Gold pairs       : {len(gold):,}")
    print(f"Predicted pairs  : {len(pred):,}")
    print(f"TP={tp:,}  FP={fp:,}  FN={fn:,}")
    print(f"Precision        : {prec:.4f}")
    print(f"Recall           : {rec:.4f}")
    print(f"F1               : {f1:.4f}")
    return pred, gold


if __name__ == "__main__":
    if len(sys.argv) != 3:
        print("Usage: evaluate.py <matches.csv> <sample_key.csv>")
        sys.exit(2)
    main(sys.argv[1], sys.argv[2])
