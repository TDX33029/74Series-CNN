"""Extend signal plan with power nets: per connector, route +5V pins cluster and +VLED pins to that
connector's cap (+ terminal) on L2, GND pins cluster to cap (-). Shortest paths, width 10.
Uses router2 occupancy rebuilt from signal plan, then routes power nets per connector (net names are global
GND/+5V/+VLED -> route each connector's local cluster as separate sub-plan entry? plan-apply works per net name:
one entry per net name combining all segments. Vias shared. We'll emit one entry per power net with all segments.)
Cap pad positions: footprint CAP-TH_BD6.0-P2.50: pads at pitch 100mil, pad size? read from live3 pads of a cap.
"""
import json,sys
live=json.load(open(r".work_conn_20261213/plan/pads_live3.json",encoding="utf-8"))
capplan=json.load(open(r".work_conn_20261213/plan/cap_place.json",encoding="utf-8"))
# cap footprint pads (from any placed cap, they're at import positions; relative geometry same after move (rotation 0 -> pads along ?))
sample=live["C1"]["pads"]
print("C1 pads:",[(p["padNumber"],p.get("net"),round(p["x"],1),round(p["y"],1),p.get("width"),p.get("height")) for p in sample])
print("C1 rotation/layer:",live["C1"]["rotation"],live["C1"]["layer"],"bbox:",live["C1"]["bbox"])
# After placing at rotation 0 centered (cx,cy), pad offsets = sample pads - sample center.
ctr=live["C1"]["center"]
off={p["padNumber"]:(p["x"]-ctr["x"],p["y"]-ctr["y"]) for p in sample}
print("pad offsets rel center:",off)
# Which pad number is + (pin1)? C1 pin1=+VLED. For +5V caps pin1=+5V, pin2=GND. So: + terminal = pad1 offset, - = pad2 offset.
json.dump({"pin1":off["1"],"pin2":off["2"]},open(r".work_conn_20261213/plan/cap_pad_offsets.json","w",encoding="utf-8"))
# target pad coords per cap at planned center (rotation 0)
tg={}
for cap,v in capplan.items():
    p1=[round(v["cx"]+off["1"][0],1),round(v["cy"]+off["1"][1],1)]
    p2=[round(v["cx"]+off["2"][0],1),round(v["cy"]+off["2"][1],1)]
    tg[cap]={"rail":v["rail"],"conn":v["conn"],"plus":p1,"minus":p2,"src":v["src"]}
json.dump(tg,open(r".work_conn_20261213/plan/cap_pad_targets.json","w",encoding="utf-8"),ensure_ascii=False,indent=1)
print("targets:",len(tg))
for k in ("C1","C2"): print(k,tg[k])
