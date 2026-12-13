import json
old=json.load(open(r".work_conn_20261213/plan/pads_live.json",encoding="utf-8"))
live=json.load(open(r".work_conn_20261213/plan/pads_live2.json",encoding="utf-8"))
# build cap->(conn,rail) map explicitly
caps=[]
designators=sorted(k for k in live if k.startswith("C2"))
print("cap designators:",designators)
for cap in designators:
    if cap=="C2": conn,rail="J20001","+VLED"
    elif cap=="C1": conn,rail="J20001","+5V"
    elif cap=="C21001": conn,rail="J20101","+5V"
    elif cap=="C21002": conn,rail="J20101","+VLED"
    else:
        body=cap[1:]; num,idx=body[:-1],body[-1]
        conn="J"+num; rail="+5V" if idx=="1" else "+VLED"
    caps.append((cap,conn,rail))
json.dump(caps,open(r".work_conn_20261213/plan/cap_map.json","w",encoding="utf-8"))
order=sorted(old.keys(),key=lambda k:-old[k]["center"]["x"])
idx={c:i for i,c in enumerate(order)}
ctrx={c:old[c]["center"]["x"] for c in order}
# channel centers: between i and i+1; ends: right of first (x=12250), left of last (x=350?) -> use board gaps
chX={}
for i in range(len(order)-1): chX[i]=(ctrx[order[i]]+ctrx[order[i+1]])/2
# assign: conn i -> channel i (its left/west channel) ; last conn (i=25) -> channel 24 too? conflict: two conns share ch24 (J21102,J21103) -> J21103 uses west end strip x=60..? board left pad min 150, edge 0: strip x<100 too narrow. Instead: conn i -> channel i-1 (east), first conn uses east end strip x 12150..12550 (width 400 fits dia 246).
assign={}  # conn -> (ch_index or 'E0', ) ; channel k is between conn k and k+1
for i,c in enumerate(order):
    assign[c]= i-1 if i>0 else "E0"
# positions: E0 strip center x = (12116+12598)/2=12357 ; y centers: -140 (upper) / -460 (lower)? top strip y -673..0 usable centers -200,-450 (cap dia 246, bbox half 123; clearance to pad top -673: -450+123=-327 ok; to edge 0: -200-123=-323 ok)
# within channel: two caps stacked vertically: rail +5V at y=-200, +VLED at y=-450 (both near their source pads' north escape)
plan={}
for cap,conn,rail in caps:
    ch=assign[conn]
    cx = 12357 if ch=="E0" else chX[ch]
    cy = -200 if rail=="+5V" else -460
    pads={int(p["padNumber"]):p for p in old[conn]["pads"]}
    srcp = pads[5] if rail=="+5V" else (pads[9] if pads[9].get("net")=="+VLED" else [p for p in pads.values() if p.get("net")=="+VLED"][0])
    plan[cap]={"conn":conn,"rail":rail,"cx":cx,"cy":cy,"src":[srcp["x"],srcp["y"]],"srcpin":int(srcp["padNumber"])}
json.dump(plan,open(r".work_conn_20261213/plan/cap_place.json","w",encoding="utf-8"),ensure_ascii=False,indent=1)
# geometry checks
allpads=[]
for ds in order:
    for p in old[ds]["pads"]: allpads.append((p["x"],p["y"],63.0,ds))
bad=[]
items=list(plan.items())
for cap,v in items:
    cx,cy=v["cx"],v["cy"]
    for (px,py,ps,ds) in allpads:
        if abs(px-cx)< (ps/2+123+10) and abs(py-cy)< (ps/2+123+10):
            bad.append((cap,ds,px,py)); break
print("pad-collision caps:",len(bad),bad[:6])
# cap-cap spacing in same channel
import collections
bych=collections.defaultdict(list)
for cap,v in plan.items(): bych[(round(v["cx"],1))].append(cap)
dup={k:v for k,v in bych.items() if len(v)>2}
print("channels with >2 caps:",dup)
print("caps total:",len(plan),"channels used:",len(bych))
for cap in ["C1","C2"]: print(cap,plan.get(cap))
