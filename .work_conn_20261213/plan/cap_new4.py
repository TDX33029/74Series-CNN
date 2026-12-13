import json,math
n=json.load(open(r".work_conn_20261213/plan/cap_place_new.json",encoding="utf-8"))
# J20201 pair: move both to same channel center x=11304.9, stagger Y widely: 5V at y=-3223 (north of pin11 row -3273? pins at -3273 x-all... cap at cx 11304 vs pads xcols 11116/11588 -> |dx|~188/283 >160 check passes horizontally even if same y)
# Use y stagger 350: 5V cy=-3400, VLED cy=-3750 (near its pin1 row -3773)
n["C202011"]["cx"]=11304.9; n["C202011"]["cy"]=-3400
n["C202012"]["cx"]=11304.9; n["C202012"]["cy"]=-3750
items=list(n.items()); bad=[]
for i,(ca,va) in enumerate(items):
    for cb,vb in items[i+1:]:
        if math.hypot(va["cx"]-vb["cx"],va["cy"]-vb["cy"])<260: bad.append((ca,cb))
print("pairs<260:",bad)
old=json.load(open(r".work_conn_20261213/plan/pads_live.json",encoding="utf-8"))
jp=[(p["x"],p["y"]) for ds in old for p in old[ds]["pads"]]
hits=[]
for cap,v in n.items():
    for px,py in jp:
        if abs(px-v["cx"])<160.5 and abs(py-v["cy"])<160.5: hits.append((cap,px,py)); break
print("pad hits:",hits)
md=[round(math.hypot((v["cx"]-49.2)-v["src"][0],v["cy"]-v["src"][1]),1) for v in n.values()]
print("plus->src min/max:",min(md),max(md))
json.dump(n,open(r".work_conn_20261213/plan/cap_place_new.json","w",encoding="utf-8"),ensure_ascii=False,indent=1)
print("OK saved cap_place_new.json")
