import json,math
live6=json.load(open(r".work_conn_20261213/plan/pads_live6.json",encoding="utf-8"))
oldmap=json.load(open(r".work_conn_20261213/plan/cap_place_new.json",encoding="utf-8"))
# template (user): J20001 east strip, centers (12240,-3375) VLED rot0 ; (12240,-3625) 5V rot270.
# rel to J20001 center (12013.5,-2223.7): dx=+226.5 ; VLED dy=-1151.3 ; 5V dy=-1401.3 (250 apart in y)
# For other connectors: east strip is the channel between conn and its EAST neighbor (or board edge for J20001).
# Channel center x between conn i and i-1 (east neighbor): use (ctrx[i]+ctrx[i-1])/2 ; for J20001 user x=12240 (=ctrx+226.5, strip center 12357? user chose 12240)
order=sorted([k for k in live6 if k.startswith("J")],key=lambda k:-live6[k]["center"]["x"])
ctrx={c:live6[c]["center"]["x"] for c in order}
ctry={c:live6[c]["center"]["y"] for c in order}
# cap per (conn,rail): from oldmap (rail corrected for C1/C2 already; verify with live6 pin1 nets below)
capof={(v["conn"],v["rail"]):cap for cap,v in oldmap.items()}
# verify: live6 pin1 net vs rail
obs={}
for cap in oldmap:
    obs[cap]={p["padNumber"]:(p.get("net") or "") for p in live6[cap]["pads"]}
mismatch=[c for c in oldmap if obs[c].get("1")!=oldmap[c]["rail"]]
print("conn order:",order)
print("rail mismatches (bottom pin1 vs plan rail):",mismatch)
for c in ("C1","C2"): print(c,obs[c])
# build new targets: for conn i>0: cx = channel center east of conn = (ctrx[i]+ctrx[i-1])/2 ; cy: VLED = ctry-1151.3, 5V = ctry-1401.3
# J20201 special: VLED source pins are at top (pin1/2 y=-3773) but template approach keeps geometry uniform: modes still VLED cap north (+250 rel to 5V). Its GND neighbors exist at both rows (pin9/10 GND at -3373). Uniform template is fine electrically (cap connects via traces).
tgt={}
for i,conn in enumerate(order):
    if i==0: cxE=12240.0
    else: cxE=(ctrx[conn]+ctrx[order[i-1]])/2
    for rail,dy,rot in (("+VLED",-1151.3,0),("+5V",-1401.3,270)):
        cap=capof.get((conn,rail))
        if not cap: print("MISSING",conn,rail); continue
        tgt[cap]={"conn":conn,"rail":rail,"cx":round(cxE,1),"cy":round(ctry[conn]+dy,1),"rot":rot}
print("targets:",len(tgt))
json.dump(tgt,open(r".work_conn_20261213/plan/cap_template_targets.json","w",encoding="utf-8"),ensure_ascii=False,indent=1)
# geometry checks: cap bbox 246.2 sq (both rot) ; J pads from live6
jp=[(p["x"],p["y"]) for ds in order for p in live6[ds]["pads"]]
hits=[]
for cap,v in tgt.items():
    for px,py in jp:
        if abs(px-v["cx"])<123.1+31.5+6 and abs(py-v["cy"])<123.1+31.5+6: hits.append((cap,px,py)); break
print("pad hits:",hits[:10],len(hits))
items=list(tgt.items()); close=[]
for i,(ca,va) in enumerate(items):
    for cb,vb in items[i+1:]:
        if abs(va["cx"]-vb["cx"])<252 and abs(va["cy"]-vb["cy"])<252: close.append((ca,cb))
print("cap-cap bbox overlaps:",close)
edge=[c for c,v in tgt.items() if v["cx"]-124<0 or v["cx"]+124>12598 or v["cy"]-124<-3937 or v["cy"]+124>0]
print("edge violations:",edge)
for c in ("C1","C2","C202011","C202012","C211031"): print(c,tgt.get(c))
