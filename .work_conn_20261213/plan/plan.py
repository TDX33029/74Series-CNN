import json,math
d=json.load(open(r".work_conn_20261213/plan/pads_live.json",encoding="utf-8"))
# board outline (verified): x 0..12598.4252, y -3937.0079..0 ; center y=-1968.5, center x=6299.2
BX0,BX1,BY0,BY1=0,12598.4252,-3937.0079,0
def pads(ds): return {int(p["padNumber"]):p for p in d[ds]["pads"]}
# order right->left by center x desc
order=sorted(d.keys(), key=lambda k:-d[k]["center"]["x"])
print("order right->left:",order)
print("centers y all:",sorted(set(round(d[k]["center"]["y"],1) for k in order)))
xs=[d[k]["center"]["x"] for k in order]
print("x range:",min(xs),max(xs),"pitch:",[round(xs[i]-xs[i+1],1) for i in range(len(xs)-1)])
# power pin y positions for first connector (all should share y-offset pattern)
for ds in order[:3]+order[-1:]:
    pp=pads(ds)
    print(ds,"Pin5(+5V) y",round(pp[5]["y"],1),"Pin9(+VLED) y",round(pp[9]["y"],1),"Pin1(GND) y",round(pp[1]["y"],1),"Pin64(GND) y",round(pp[64]["y"],1),"Pin11 y",round(pp[11]["y"],1))
# check all connectors have identical net-per-pin-number
ref={int(p["padNumber"]):p.get("net") for p in d[order[0]]["pads"]}
bad=[]
for ds in order[1:]:
    m={int(p["padNumber"]):p.get("net") for p in d[ds]["pads"]}
    if m!=ref: bad.append(ds)
print("connectors with different pin-net map vs J20001:",bad)
print("pin-net map (first 12):",{k:ref[k] for k in sorted(ref)[:12]})
# distinct nets on backplane
nets=set()
for ds in order:
    for p in d[ds]["pads"]: nets.add(p.get("net"))
print("distinct nets count:",len(nets))
print("power nets:",sorted(n for n in nets if n in ("GND","+5V","+VLED")))
print("signal nets:",len([n for n in nets if n not in ("GND","+5V","+VLED")]))
