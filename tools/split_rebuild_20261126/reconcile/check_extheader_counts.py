# -*- coding: utf-8 -*-
import glob, json, os, re, sys
sys.stdout.reconfigure(encoding="utf-8")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
AUTH = os.path.join(ROOT, ".work", "auth")
eda = {}
for l in open(os.path.join(ROOT, ".work", "conn_survey2.log"), encoding="utf-8"):
    m = re.search(r"\s(B\d+A-\d+_\w+)\s+EDA=\s*(\d+)", l)
    if m:
        eda[m.group(1)] = int(m.group(2))
for g in ["B05A_POOL1", "B06A_CONV2", "B07A_POOL2", "B08A_FC1", "B09A_FC2",
          "B10A_ARGMAX", "B11A_BUSFAB", "B12A_HOSTIO", "B13A_LUT"]:
    for p in sorted(glob.glob(os.path.join(AUTH, f"{g}_pcb_b*.json"))):
        if ".before" in p or "bak" in p:
            continue
        d = json.load(open(p, encoding="utf-8"))
        idx = int(re.search(r"pcb_b(\d+)", p).group(1))
        bn = f"{g[:4]}-{idx}_{g.split('_')[1]}"
        exp = len(d["parts"]) + len(d["conns"])
        if bn in eda and eda[bn] != exp:
            print(f"{bn:20s} EDA={eda[bn]} 期望={exp} 差={eda[bn]-exp:+d}")
