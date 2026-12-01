# -*- coding: utf-8 -*-
import os, sys, json, collections
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from merge_export import parse_protel2, netlist_path

GROUPS = [
    ("B05", ["B05A-%d_POOL1"%i for i in range(1,5)]),
    ("B06", ["B06A-%d_CONV2"%i for i in range(1,11)]),
    ("B07", ["B07A-%d_POOL2"%i for i in range(1,5)]),
    ("B08", ["B08A-%d_FC1"%i for i in range(1,13)]),
    ("B09", ["B09A-%d_FC2"%i for i in range(1,13)]),
    ("B10", ["B10A-%d_ARGMAX"%i for i in range(1,5)]),
]
RAIL = {"GND","+5V","+VLED"}

def pinmap(mod, board, ref):
    p = netlist_path(mod, board)
    comps, nets = parse_protel2(p)
    m = {}
    for net, pins in nets.items():
        for r, pin in pins:
            if r == ref:
                m[str(pin)] = net
    return m, p

rows=[]
for mod, boards in GROUPS:
    for i in range(len(boards)-1):
        up, lo = boards[i], boards[i+1]
        a,pa = pinmap(mod, up, "J3")
        b,pb = pinmap(mod, lo, "J1")
        diff=[]; miss=[]; same=[]; alias=[]
        for k in [str(x) for x in range(1,61)]:
            x,y = a.get(k), b.get(k)
            if x is None or y is None: miss.append((k,x,y))
            elif x != y:
                # alias if same last path segment
                sx = x.rstrip("/").split("/")[-1]; sy = y.rstrip("/").split("/")[-1]
                (alias if sx==sy else diff).append((k,x,y))
            else: same.append(k)
        rows.append(dict(module=mod, upper=up, lower=lo, same=len(same), alias=len(alias),
                         diff=len(diff), miss=len(miss),
                         alias_ex=alias[:4], diff_ex=diff[:4], miss_ex=miss[:4],
                         file_up=os.path.basename(pa), file_lo=os.path.basename(pb)))
print("%-4s %-16s %-16s %5s %6s %5s %5s" % ("grp","upper","lower","same","alias","diff","miss"))
for r in rows:
    print("%-4s %-16s %-16s %5d %6d %5d %5d" % (r["module"],r["upper"],r["lower"],r["same"],r["alias"],r["diff"],r["miss"]))
    if r["diff_ex"]: print("     DIFF",r["diff_ex"])
    if r["miss_ex"]: print("     MISS",r["miss_ex"])
    if r["alias_ex"]: print("     ALIAS",r["alias_ex"])
json.dump(rows, open(os.path.join(os.path.dirname(os.path.abspath(__file__)),"seam_base2.json"),"w"), ensure_ascii=False, indent=1)
