import json,math
n=json.load(open(r".work_conn_20261213/plan/cap_place_new.json",encoding="utf-8"))
old=json.load(open(r".work_conn_20261213/plan/pads_live.json",encoding="utf-8"))
order=sorted(old.keys(),key=lambda k:-old[k]["center"]["x"])
# group caps by conn, stagger y: +5V cap cy-150, +VLED cap cy+150 (src rows 200 apart -> centers 500 apart) ; J20201 special: src rows 200 apart too, same rule works
byconn={}
for cap,v in n.items(): byconn.setdefault(v["conn"],[]).append(cap)
for conn,caps in byconn.items():
    for cap in caps:
        v=n[cap]
        v["cy"]=v["src"][1]+(-150 if v["rail"]=="+5V" else 150)
        v["cy"]=max(v["cy"],-3794)
items=list(n.items()); bad=[]
for i,(ca,va) in enumerate(items):
    for cb,vb in items[i+1:]:
        d=math.hypot(va["cx"]-vb["cx"],va["cy"]-vb["cy"])
        if d<260: bad.append((ca,cb,round(d,1)))
print("pairs <260:",bad)
jp=[(p["x"],p["y"]) for ds in order for p in old[ds]["pads"]]
hits=[]
for cap,v in n.items():
    for px,py in jp:
        if abs(px-v["cx"])<160 and abs(py-v["cy"])<160: hits.append((cap,px,py)); break
print("pad hits:",hits[:8],len(hits))
# J20201 VLED cap cy: src y=-3773+150=-3623 vs 5V cap -3573-150=-3723 -> dist 100?? both near same rows! J20201: 5V row -3573, VLED row -3773. staggered: 5V at -3723, VLED at -3623 -> 100 apart same x -> BAD. Fix J20201 pair: put 5V cap at (cx, -3350) north, VLED at (cx,-3900+..) can't south. Instead stagger X for J20201 pair: +5V cx-80, +VLED cx+80 (same channel width allows? channel pad gap 372, cap dia 246, offset 80 each side -> edges at cx-203..cx+203 vs pads... check hits after)
i=order.index("J20201")
for cap in byconn["J20201"]:
    v=n[cap]
    # reset to src rows then x-stagger
    v["cy"]=v["src"][1]
    v["cx"]+= (-95 if v["rail"]=="+5V" else 95)
items=list(n.items()); bad=[]
for i,(ca,va) in enumerate(items):
    for cb,vb in items[i+1:]:
        d=math.hypot(va["cx"]-vb["cx"],va["cy"]-vb["cy"])
        if d<260: bad.append((ca,cb,round(d,1)))
print("after J20201 fix pairs <260:",bad)
hits=[]
for cap,v in n.items():
    for px,py in jp:
        if abs(px-v["cx"])<160 and abs(py-v["cy"])<160: hits.append((cap,px,py)); break
print("pad hits2:",hits[:8],len(hits))
md=[round(math.hypot((v["cx"]-49.2)-v["src"][0],v["cy"]-v["src"][1]),1) for v in n.values()]
print("plus->src dist min/max:",min(md),max(md))
json.dump(n,open(r".work_conn_20261213/plan/cap_place_new.json","w",encoding="utf-8"),ensure_ascii=False,indent=1)
