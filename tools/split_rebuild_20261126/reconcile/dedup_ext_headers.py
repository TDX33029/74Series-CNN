#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""按“一个组只保留 1 个外部 2×32 排针”清理源布局。

保留规则：每组保留编号以 01 结尾的排针（J20401/J20501/...），其余 J20xxx 删除。
B05 组的结果即只在 B05-1 保留 J20401，B05-4 的 J20402 删除。
"""
import glob, json, os, shutil, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
AUTH = os.path.join(ROOT, ".work", "auth")
BAK = os.path.join(ROOT, ".work", "backup_extheader_dedup_20261130")
sys.stdout.reconfigure(encoding="utf-8")

GROUPS = ["B05A_POOL1", "B06A_CONV2", "B07A_POOL2", "B08A_FC1", "B09A_FC2",
          "B10A_ARGMAX", "B11A_BUSFAB", "B12A_HOSTIO", "B13A_LUT"]
os.makedirs(BAK, exist_ok=True)
summary = []
for g in GROUPS:
    kept = []
    removed = []
    for p in sorted(glob.glob(os.path.join(AUTH, f"{g}_pcb_b*.json"))):
        if ".before" in p or "bak" in p:
            continue
        d = json.load(open(p, encoding="utf-8"))
        hs = [x for x in d["parts"] if "HDR-TH_64P" in str(x.get("fp", ""))]
        if not hs:
            continue
        shutil.copy2(p, os.path.join(BAK, os.path.basename(p)))
        keep_here, drop_here = [], []
        for h in hs:
            if str(h["ref"]).endswith("01") and not kept:
                keep_here.append(h)
            else:
                drop_here.append(h)
        if drop_here:
            d["parts"] = [x for x in d["parts"] if x not in drop_here]
            with open(p, "w", encoding="utf-8") as f:
                json.dump(d, f, ensure_ascii=False, indent=1)
        kept += [(h["ref"], os.path.basename(p)) for h in keep_here]
        removed += [(h["ref"], os.path.basename(p)) for h in drop_here]
    summary.append((g, kept, removed))
    print(f"{g}: 保留 {kept} 删除 {len(removed)} 个 {removed}", flush=True)
print("\n合计保留", sum(len(k) for _, k, _ in summary), "删除", sum(len(r) for _, _, r in summary))
