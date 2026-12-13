import json,collections
live4=json.load(open(r".work_conn_20261213/plan/pads_live4.json",encoding="utf-8"))
plan=json.load(open(r".work_conn_20261213/plan/cap_place.json",encoding="utf-8"))
# observed bottom nets per cap
obs={}
for cap in plan:
    obs[cap]={p["padNumber"]:(p.get("net") or "") for p in live4[cap]["pads"]}
bad=[c for c in plan if obs[c].get("1")!=plan[c]["rail"] or obs[c].get("2")!="GND"]
print("caps whose bottom pin1 != planned rail:",bad)
# verify J pads unchanged
old=json.load(open(r".work_conn_20261213/plan/pads_live.json",encoding="utf-8"))
order=sorted(old.keys(),key=lambda k:-old[k]["center"]["x"])
chanc={}
for a,b in zip(order,order[1:]): chanc[(a,b)]=(old[a]["center"]["x"]+old[b]["center"]["x"])/2
assign={}
for i,c in enumerate(order): assign[c]= i-1 if i>0 else "E0"
newplan={}
for cap,v in plan.items():
    conn,rail=v["conn"],v["rail"]
    pads={int(p["padNumber"]):p for p in live4[conn]["pads"]}
    src = pads[5] if rail=="+5V" else (pads[9] if pads[9].get("net")=="+VLED" else [p for p in pads.values() if p.get("net")=="+VLED"][0])
    ch=assign[conn]
    cx = 12357 if ch=="E0" else chanc[(order[0],order[1])] if False else None
    # channel east of conn = between conn and its west neighbor: index i-1 in chanc keys order[i-1],order[i]
    i=order.index(conn)
    if i==0: cx=12357
    else: cx=chanc[(order[i-1],order[i])]
    cy=src["y"]
    # nudge x away from source pad column if too close: pad x is conn pad col (e.g. 12061); channel center distance ~236 fine
    newplan[cap]={"conn":conn,"rail":rail,"cx":round(cx,1),"cy":round(cy,1),"src":[src["x"],src["y"]],"srcpin":int(src["padNumber"])}
# checks: cap-cap, cap-pad (from live4 J pads + cap pads approx dia 246x246 bbox? use bbox from live4 rel: w246 h246)
def bbox(v): return (v["cx"]-123,v["cy"]-123,v["cx"]+123,v["cy"]+123)
items=list(newplan.items())
def ov(a,b): return not (a[2]<b[0] or b[2]<a[0] or a[3]<b[1] or b[3]<a[1])
cc=[(ca,cb) for i,(ca,va) in enumerate(items) for cb,vb in items[i+1:] if ov((lambda v:(v["cx"]-123,v["cy"]-123,v["cx"]+123,v["cy"]+123))(va),(lambda v:(v["cx"]-123,v["cy"]-123,v["cx"]+123,v["cy"]+123))(vb))]
print("cap-cap bbox overlaps:",cc)
jpads=[(p["x"],p["y"],63) for ds in order for p in live4[ds]["pads"]]
pc=[]
for cap,v in newplan.items():
    b=bbox(v)
    for px,py,ps in jpads:
        if b[0]-6 < px < b[2]+6 and b[1]-6 < py < b[3]+6: pc.append((cap,px,py)); break
print("cap-Jpad bbox hits:",pc[:10],"count",len(pc))
# min distance cap-plus-pad(center-49.2) to src pad center
md=[]
for cap,v in newplan.items():
    plusx=v["cx"]-49.2
    md.append(abs(plusx-v["src"][0]))
print("plus-to-src |dx| min/max:",round(min(md),1),round(max(md),1))
# board edge: cap bbox within outline?
edge=[c for c,v in newplan.items() if v["cx"]-123<10 or v["cx"]+123>12588 or v["cy"]-123<-3927 or v["cy"]+123>0]
print("edge violations:",edge)
json.dump(newplan,open(r".work_conn_20261213/plan/cap_place_new.json","w",encoding="utf-8"),ensure_ascii=False,indent=1)
for c in ("C1","C2","C202011","C211031"): print(c,newplan.get(c))
