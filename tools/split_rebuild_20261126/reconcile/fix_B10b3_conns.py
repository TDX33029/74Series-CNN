# -*- coding: utf-8 -*-
import json, shutil, os
p = r".work\auth\B10A_ARGMAX_pcb_b3.json"
shutil.copy(p, p + ".bak_before_conns_midfix")
d = json.load(open(p, encoding="utf-8"))
d["conns"] = {
    "J1": [1968, 2993, 1],
    "J2": [1968, 3052.762, 2],
    "J3": [1968, 175.5845, 1],
    "J4": [1968, 235.3464534, 2],
}
json.dump(d, open(p, "w", encoding="utf-8", newline="\n"),
          ensure_ascii=False, indent=1)
print("fixed", d["conns"])
