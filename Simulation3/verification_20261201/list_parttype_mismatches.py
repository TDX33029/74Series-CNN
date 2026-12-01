# -*- coding: utf-8 -*-
"""List logic-family mismatches between the pre-split DUT map and current model."""
import csv
import json

ROOT = r"D:\Document\tempPrj\74Series-CNN"
old_path = ROOT + r"\tools\split_rebuild_20261126\sim_final\rtl_eda\instance_map_eda.csv"
cur_path = ROOT + r"\Simulation3\merged_joint_current.json"
out_path = ROOT + r"\Simulation3\verification_20261201\parttype_mismatches.csv"

ORDER = [
    "74HC00", "74HC02", "74HC04", "74HC08", "74HC32", "74HC74",
    "74HCT273", "74HCT574", "74HC161", "74HC157", "74HCT541",
    "74HC245", "74HCT245", "74HC138", "74HC238", "74HC148",
    "74HC283", "74HC85", "74HC688", "74HC86",
]


def cls(s):
    u = (s or "").upper()
    for t in ORDER:
        if t in u:
            return t
    return ""


rows = list(csv.DictReader(open(old_path, encoding="utf-8-sig")))
old = {r["ref"]: r for r in rows}
cur = json.load(open(cur_path, encoding="utf-8"))["comps"]

out = []
for key, v in sorted(cur.items()):
    ref = v["ref"]
    o = old.get(ref)
    if not o:
        continue
    a, b = cls(o["parttype"]), cls(v["parttype"])
    if a and b and a != b:
        out.append((key, ref, o["parttype"], v["parttype"], a, b))

with open(out_path, "w", newline="", encoding="utf-8") as f:
    w = csv.writer(f)
    w.writerow(["board_ref", "ref", "old_parttype", "current_parttype", "old_class", "current_class"])
    w.writerows(out)
print("mismatches", len(out))
for row in out[:10]:
    print(row)
