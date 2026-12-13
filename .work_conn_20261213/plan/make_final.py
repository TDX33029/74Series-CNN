import json,math,copy
plan=json.load(open(r".work_conn_20261213/plan/plan_v18c.json",encoding="utf-8"))
by={e["net"]:e for e in plan}
vled=by["+VLED"]; gnd=by["GND"]
# --- fix 1: reroute VLED seg9 diagonal via east detour (keep H/V/45, same endpoints) ---
old=vled["lines"][9]
assert old=={"Layer":0,"X1":12062.5,"Y1":-3762.5,"X2":12187.5,"Y2":-3637.5}, old
# new polyline: east H 125 -> NE diag 100 -> north V 25 (endpoint preserved), on Layer 0
newsegs=[
 {"Layer":0,"X1":12062.5,"Y1":-3762.5,"X2":12187.5,"Y2":-3762.5},
 {"Layer":0,"X1":12187.5,"Y1":-3762.5,"X2":12287.5,"Y2":-3662.5},
 {"Layer":0,"X1":12287.5,"Y1":-3662.5,"X2":12287.5,"Y2":-3612.5},
 {"Layer":0,"X1":12287.5,"Y1":-3612.5,"X2":12187.5,"Y2":-3612.5},
]
vled["lines"][9:10]=newsegs
# --- fix 2: outline offenders (segment endpoints outside inset box) ---
BX0,BX1,BY0,BY1=0,12598.4252,-3937.0079,0
def inset_ok(ln,w):
    ins=w/2+11.81
    return not (min(ln["X1"],ln["X2"])<BX0+ins or max(ln["X1"],ln["X2"])>BX1-ins or min(ln["Y1"],ln["Y2"])<BY0+ins or max(ln["Y1"],ln["Y2"])>BY1-ins)
removed_out=[]
for e in plan:
    if e["failed"]: continue
    keep=[]
    for ln in e["lines"]:
        if inset_ok(ln,e["width"]): keep.append(ln)
        else: removed_out.append((e["net"],ln))
    e["lines"]=keep
print("removed outline segs:",len(removed_out))
for x in removed_out[:10]: print(x)
# nets whose copper became disconnected by these removals: report (will be in failed list for user)
# connectivity check per net: union-find over segment endpoints + vias bridging layers
def net_ok(e):
    segs=e["lines"]
    if not segs: return False
    parent={}
    def find(k):
        parent.setdefault(k,k)
        while parent[k]!=k:
            parent[k]=parent[parent[k]]; k=parent[k]
        return k
    def union(a,b):
        parent.setdefault(a,a); parent.setdefault(b,b)
        ra,rb=find(a),find(b)
        if ra!=rb: parent[ra]=rb
    viaset={(v[0],v[1]) for v in e["vias"]}
    for ln in segs:
        a=(ln["X1"],ln["Y1"],ln["Layer"]); b=(ln["X2"],ln["Y2"],ln["Layer"])
        union(a,b)
        union(a,(ln["X1"],ln["Y1"],-1)); union(b,(ln["X2"],ln["Y2"],-1))
    # via points connect all layers at that xy
    byxy={}
    for ln in segs:
        for p in [(ln["X1"],ln["Y1"]),(ln["X2"],ln["Y2"])]:
            if p in viaset: byxy.setdefault(p,[]).append((p[0],p[1],ln["Layer"]))
    for p,keys in byxy.items():
        for k in keys[1:]: union(keys[0],k)
    roots={find((ln["X1"],ln["Y1"],-1)) for ln in segs}
    return len(roots)==1
broken=[]
for e in plan:
    if e["failed"] or not e["lines"]: continue
    if not net_ok(e): broken.append(e["net"])
print("nets broken by outline removal:",len(broken),broken[:20])
# mark broken nets failed (leave copper out entirely -> no floating copper on board)
bset=set(broken)
for e in plan:
    if e["net"] in bset:
        e["lines"]=[]; e["vias"]=[]; e["failed"]=True
json.dump(plan,open(r".work_conn_20261213/plan/plan_final_v18.json","w",encoding="utf-8"))
print("routed:",sum(1 for e in plan if not e["failed"]),"failed:",sum(1 for e in plan if e["failed"]))
failed_nets=sorted(e["net"] for e in plan if e["failed"])
json.dump(failed_nets,open(r".work_conn_20261213/plan/failed_final_v18.json","w",encoding="utf-8"),ensure_ascii=False,indent=1)
print("failed sample:",failed_nets[:15])
