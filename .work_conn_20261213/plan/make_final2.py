import json,math
plan=json.load(open(r".work_conn_20261213/plan/plan_v18c.json",encoding="utf-8"))
by={e["net"]:e for e in plan}
vled=by["+VLED"]
old=vled["lines"][9]
assert old=={"Layer":0,"X1":12062.5,"Y1":-3762.5,"X2":12187.5,"Y2":-3637.5}, old
vled["lines"][9:10]=[
 {"Layer":0,"X1":12062.5,"Y1":-3762.5,"X2":12187.5,"Y2":-3762.5},
 {"Layer":0,"X1":12187.5,"Y1":-3762.5,"X2":12287.5,"Y2":-3662.5},
 {"Layer":0,"X1":12287.5,"Y1":-3662.5,"X2":12287.5,"Y2":-3612.5},
 {"Layer":0,"X1":12287.5,"Y1":-3612.5,"X2":12187.5,"Y2":-3612.5},
]
json.dump(plan,open(r".work_conn_20261213/plan/plan_final_v18.json","w",encoding="utf-8"))
print("routed:",sum(1 for e in plan if not e["failed"]),"failed:",sum(1 for e in plan if e["failed"]),"segs:",sum(len(e['lines']) for e in plan),"vias:",sum(len(e['vias']) for e in plan))
# pad reach: endpoint set (grid snapped) must include snapped pad coord, or pad lies on a segment
live=json.load(open(r".work_conn_20261213/plan/pads_new_layout.json",encoding="utf-8"))
STEP=25; OFF=12.5
def snap(x): return OFF+round((x-OFF)/STEP)*STEP
def on_seg(px,py,ln):
    x1,y1,x2,y2=ln["X1"],ln["Y1"],ln["X2"],ln["Y2"]
    dx,dy=x2-x1,y2-y1
    if dx==0 and dy==0: return px==x1 and py==y1
    cross=(px-x1)*dy-(py-y1)*dx
    if abs(cross)>1e-6: return False
    return min(x1,x2)-1<=px<=max(x1,x2)+1 and min(y1,y2)-1<=py<=max(y1,y2)+1
padnets={}
for ds,info in live.items():
    for p in info["pads"]:
        padnets.setdefault(p.get("net") or "",[]).append((ds,p["x"],p["y"]))
bad=[]
pok=0; ptot=0
for e in plan:
    if e["failed"]: continue
    net=e["net"]; ends=set()
    for ln in e["lines"]: ends.add((ln["X1"],ln["Y1"])); ends.add((ln["X2"],ln["Y2"]))
    for v in e["vias"]: ends.add((v[0],v[1]))
    for ds,x,y in padnets.get(net,[]):
        ptot+=1
        sx,sy=snap(x),snap(y)
        if (sx,sy) in ends or any(on_seg(sx,sy,ln) for ln in e["lines"]): pok+=1
        else: bad.append((net,ds,round(x,1),round(y,1)))
print(f"pad reach: {pok}/{ptot}")
print("unreached:",len(bad))
for b in bad[:30]: print(b)
json.dump({"unreached":bad},open(r".work_conn_20261213/plan/plan_final_v18_reach.json","w",encoding="utf-8"),ensure_ascii=False)
