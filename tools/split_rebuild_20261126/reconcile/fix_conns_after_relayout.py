# -*- coding: utf-8 -*-
import json, os, shutil
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
AUTH = os.path.join(ROOT, ".work", "auth")
spec = [("B07A_POOL2", 1), ("B08A_FC1", 1), ("B08A_FC1", 12),
        ("B10A_ARGMAX", 1), ("B11A_BUSFAB", 1), ("B12A_HOSTIO", 1)]
for g, n in spec:
    p = os.path.join(AUTH, "%s_pcb_b%d.json" % (g, n))
    d = json.load(open(p, encoding="utf-8"))
    shutil.copy(p, p + ".bak_before_connfix")
    nb = len(json.load(open(os.path.join(AUTH, g + "_build.json"),
                            encoding="utf-8"))["boards"])
    top = {"J3": [1968, 235.3464534, 2], "J4": [1968, 3052.762, 2]}
    bot = {"J1": [1968, 2993, 1], "J2": [1968, 175.5845, 1]}
    mid = {"J1": [1968, 2993, 1], "J2": [1968, 3052.762, 2],
           "J3": [1968, 175.5845, 1], "J4": [1968, 235.3464534, 2]}
    if nb == 1:
        c = {**top, **bot}
    elif n == 1:
        c = top
    elif n == nb:
        c = bot
    else:
        c = mid
    d["conns"] = c
    json.dump(d, open(p, "w", encoding="utf-8", newline="\n"),
              ensure_ascii=False, indent=1)
    print(g, n, c)
