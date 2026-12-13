import json,collections
plan=json.load(open(r".work_conn_20261213/plan/plan_final_v18.json",encoding="utf-8"))
d=json.load(open(r".work_conn_20261213/plan/drc_final.json",encoding="utf-8"))
def find_viol(name):
    for v in (d.get("violations") or []):
        if v.get("name")==name:
            out=[]
            for sub in v.get("list") or []:
                out+=sub.get("list") or []
            return out
    return []
clr=find_viol("Clearance Error")
print("clearance items:",len(clr))
cats=collections.Counter(x.get("errorObjType") for x in clr)
print(dict(cats))
rows=[]
for x in clr:
    ed=(x.get("explanation") or {}).get("errData") or {}
    rows.append((x.get("errorObjType"), x.get("obj1",{}).get("suffix"), x.get("obj2",{}).get("suffix"), ed.get("minDistance"), ed.get("obj1Type"), ed.get("obj2Type"), ed.get("obj1Suffix"), ed.get("obj2Suffix")))
    #print(rows[-1])
# build track primitive map: need board tracks. Load via track-list dump saved? we have plan only.
# Match offending tracks by suffix net parsing: obj suffix like "(net): e15723" or "(net): J.." For Track obj, suffix third token? Use pos to match nearest plan segment midpoint.
import math
def seg_pt(x1,y1,x2,y2,px,py):
    dx,dy=x2-x1,y2-y1; L2=dx*dx+dy*dy
    if L2==0: return math.hypot(px-x1,py-y1)
    t=max(0,min(1,((px-x1)*dx+(py-y1)*dy)/L2)); return math.hypot(px-(x1+t*dx),py-(y1+t*dy))
# pos in DRC json is in 10mil units? sample pos x=683.2 -> mil 6832? errData position x 683.2 (units 10mil => 6832mil). Plan coords in mil.
targets=[]
for x in clr:
    ed=(x.get("explanation") or {}).get("errData") or {}
    pos=ed.get("position") or x.get("pos") or {}
    px=(pos.get("x") or 0)*10; py=(pos.get("y") or 0)*10
    targets.append((px,py,x.get("errorObjType"),ed.get("minDistance"),ed.get("obj1Suffix"),ed.get("obj2Suffix"),ed.get("layerIds")))
badsegs=set()
for ti,(px,py,typ,md,s1,s2,layers) in enumerate(targets):
    hit=None
    for e in plan:
        if e["failed"]: continue
        for li,ln in enumerate(e["lines"]):
            if seg_pt(ln["X1"],ln["Y1"],ln["X2"],ln["Y2"],px,py)<30:
                hit=(e["net"],li,ln); break
        if hit: break
    print(ti,typ,"dist",md,"pos",(round(px),round(py)),"layers",layers,"->",hit[0] if hit else None, hit[1] if hit else "", (s1 or "")[:60],"||",(s2 or "")[:60])
    if hit: badsegs.add((hit[0],hit[1]))
print("bad segs:",sorted(badsegs))
# connectivity of affected nets: remove those segs where removing keeps (nearly) connected; simpler: mark whole net failed if its bad segs disconnect pads
by={e["net"]:e for e in plan}
def pad_reach(e):
    ends=set()
    for ln in e["lines"]: ends.add((ln["X1"],ln["Y1"])); ends.add((ln["X2"],ln["Y2"]))
    for v in e["vias"]: ends.add((v[0],v[1]))
    # simple connectivity via union by shared endpoints + via xy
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
    vsegs=[ln for ln in e["lines"]]
    for ln in vsegs:
        union((ln["X1"],ln["Y1"]),(ln["X2"],ln["Y2"]))
    vt={(v[0],v[1]) for v in e["vias"]}
    for ln in vsegs:
        for p in [(ln["X1"],ln["Y1"]),(ln["X2"],ln["Y2"])]:
            if p in vt: union(p,("via",p))
    # components among endpoints
    comps=collections.defaultdict(list)
    for ln in vsegs:
        comps[find((ln["X1"],ln["Y1"]))].append(ln)
    return len(comps)
affected=sorted({n for n,_ in badsegs})
print("affected nets:",affected)
# surgical: remove bad segs in place (indices shift -> filter)
for net in affected:
    e=by[net]
    drop={i for n,i in badsegs if n==net}
    e["lines"]=[ln for i,ln in enumerate(e["lines"]) if i not in drop]
    print(net,"removed",len(drop),"remaining segs",len(e["lines"]),"components(rough)",pad_reach(e))
json.dump(plan,open(r".work_conn_20261213/plan/plan_final_v19.json","w",encoding="utf-8"))
print("saved plan_final_v19.json")
