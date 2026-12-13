import json,math
n=json.load(open(r".work_conn_20261213/plan/cap_place_new.json",encoding="utf-8"))
live4=json.load(open(r".work_conn_20261213/plan/pads_live4.json",encoding="utf-8"))
old=json.load(open(r".work_conn_20261213/plan/pads_live.json",encoding="utf-8"))
for cap,v in n.items():
    if cap in ("C1","C2"): v["rail"]="+VLED" if cap=="C1" else "+5V"; v["cy"]=-3773.7 if cap=="C1" else -3573.7
    # ensure cy not too close to bottom edge: bbox bottom cy-123 >= -3937+20
    v["cy"]=max(v["cy"],-3794)
    # E0 caps: C1/C2 same x -> stagger x by rail (C1 east, C2 west)? E0 strip x 12116..12598 (482 wide) fits 2 side-by-side? dia246x2=492>482 tight. Stagger y instead: C1 y=-3794, C2 y=-3573 (200 apart in y, same x as before ok 246 dia -> 200<246 overlap!). So stagger x: C1 cx=12280, C2 cx=12490 (210 apart) + y offset both -> dist sqrt(210^2+200^2)=290>246 ok
n["C1"]["cx"]=12280; n["C2"]["cx"]=12490
n["C1"]["cy"]=-3740; n["C2"]["cy"]=-3540
# check all pairs center distance >= 260 (246+14)
items=list(n.items()); bad=[]
for i,(ca,va) in enumerate(items):
    for cb,vb in items[i+1:]:
        d=math.hypot(va["cx"]-vb["cx"],va["cy"]-vb["cy"])
        if d<260: bad.append((ca,cb,round(d,1)))
print("pairs <260:",bad)
# pad hits with real J pad coords
jp=[(p["x"],p["y"]) for ds in old for p in old[ds]["pads"]]
hits=[]
for cap,v in n.items():
    for px,py in jp:
        if abs(px-v["cx"])<123+31.5+6 and abs(py-v["cy"])<123+31.5+6: hits.append((cap,px,py)); break
print("pad hits:",hits[:8],len(hits))
# recompute src pad for C1/C2 rails swapped
for cap in ("C1","C2"):
    conn=n[cap]["conn"]; rail=n[cap]["rail"]
    pads={int(p["padNumber"]):p for p in live4[conn]["pads"]}
    src=pads[5] if rail=="+5V" else pads[9]
    n[cap]["src"]=[src["x"],src["y"]]; n[cap]["srcpin"]=int(src["padNumber"])
json.dump(n,open(r".work_conn_20261213/plan/cap_place_new.json","w",encoding="utf-8"),ensure_ascii=False,indent=1)
print("saved. C1/C2:",n["C1"],n["C2"])
# distance plus-pad(-49.2x) to src
md=[round(abs((v["cx"]-49.2)-v["src"][0]),1) for v in n.values()]
print("|dx| plus->src min/max:",min(md),max(md))
