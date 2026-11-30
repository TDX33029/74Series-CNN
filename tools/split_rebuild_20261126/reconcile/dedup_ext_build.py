# -*- coding: utf-8 -*-
"""同步清理 build.json 里的重复外部排针（ext_conns / n_devs）。"""
import copy, glob, json, os, shutil, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
AUTH = os.path.join(ROOT, ".work", "auth")
BAK = os.path.join(ROOT, ".work", "backup_extheader_dedup_20261130")
sys.stdout.reconfigure(encoding="utf-8")
KEEP = {"B05A_POOL1": "J20401", "B06A_CONV2": "J20501", "B07A_POOL2": "J20601",
        "B08A_FC1": "J20701", "B09A_FC2": "J20801", "B10A_ARGMAX": "J20901",
        "B11A_BUSFAB": "J21001", "B12A_HOSTIO": "J21101"}
for g, keepref in KEEP.items():
    p = os.path.join(AUTH, f"{g}_build.json")
    if not os.path.exists(p):
        continue
    shutil.copy2(p, os.path.join(BAK, os.path.basename(p)))
    d = json.load(open(p, encoding="utf-8"))
    for b in d["boards"]:
        old = b.get("ext_conns") or []
        new = [e for e in old if e.get("ref") == keepref]
        if len(new) != len(old):
            b["ext_conns"] = new
            b["n_devs"] = b.get("n_devs", 0) - (len(old) - len(new))
            print(f"{g} 板{b['board']} 删 {[e['ref'] for e in old if e.get('ref') != keepref]}")
    with open(p, "w", encoding="utf-8") as f:
        json.dump(d, f, ensure_ascii=False, indent=1)
