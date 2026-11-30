# -*- coding: utf-8 -*-
"""把 ext_headers.json 从“按板切片 29 个”改为“每组只保留 ...01 的 1 个”。"""
import json, os, shutil, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = os.path.join(ROOT, ".work", "auth", "ext_headers.json")
BAK = os.path.join(ROOT, ".work", "backup_extheader_dedup_20261130", "ext_headers.json")
sys.stdout.reconfigure(encoding="utf-8")
os.makedirs(os.path.dirname(BAK), exist_ok=True)
shutil.copy2(P, BAK)
d = json.load(open(P, encoding="utf-8"))
keep = []
for h in d["headers"]:
    if str(h["ref"]).endswith("01"):
        keep.append(h)
d["headers"] = keep
for g in d["groups"]:
    d["groups"][g]["n_headers"] = sum(1 for h in keep if h["group"] == g)
with open(P, "w", encoding="utf-8") as f:
    json.dump(d, f, ensure_ascii=False, indent=1)
print("保留", [(h["group"], h["ref"], h["board"]) for h in keep])
print({g: v["n_headers"] for g, v in d["groups"].items()})
