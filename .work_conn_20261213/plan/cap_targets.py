import json
live=json.load(open(r".work_conn_20261213/plan/pads_live2.json",encoding="utf-8"))
old=json.load(open(r".work_conn_20261213/plan/pads_live.json",encoding="utf-8"))
# map cap designator -> connector (by suffix scheme): C<num>1/2 where num=J number; pilot: C21001->J20101, C21002->J20101
def conn_of(cap):
    body=cap[1:]  # e.g. 200011, 21001, 202011
    if len(body)==6: num,idx=body[:5],body[5]
    elif len(body)==5: num,idx=body[:4],body[4]  # pilot short: 21001 -> J20101? body '21001': num='2100'?? fix below
    else: return None
    return "J"+num, idx
# pilot caps need explicit map
EXPLICIT={"C21001":("J20101","1"),"C21002":("J20101","2"),"C2":("J20001","vled-old"),"C1":("J20001","5v-old")}
targets={}
for cap in live:
    if not cap.startswith("C2"): continue
    if cap in EXPLICIT: conn,idx=EXPLICIT[cap]
    else:
        body=cap[1:]
        num,idx=body[:-1],body[-1]
        conn="J"+num
    pads={int(p["padNumber"]):p for p in old[conn]["pads"]}
    # choose: +5V cap -> pin5 pad; +VLED cap -> pin9 pad (both nets exist on every conn; J20201 pin9=GND so use pin1 +VLED there)
    if idx=="1" or idx=="5v-old":
        srcnet="+5V"; pp=pads[5] if pads[5].get("net")=="+5V" else [p for p in pads.values() if p.get("net")=="+5V"][0]
    else:
        srcnet="+VLED"
        pp=pads[9] if pads[9].get("net")=="+VLED" else [p for p in pads.values() if p.get("net")=="+VLED"][0]
    cx,cy=pp["x"],pp["y"]
    # offset outward: x = conn center x (caps in channel center below pins? place south of pad row end)
    ccx=old[conn]["center"]["x"]
    tx,ty=ccx, cy-320  # 320mil south of the power pad row (toward board bottom edge y=-3937; pads y~-3573 -> -3893 too close edge!)
    # pins at y -3773..-673; bottom edge -3937. South offset limited. Instead offset NORTH (toward board top, y up to 0): ty = cy+320
    ty=cy+800  # placeholder refined below by geometry check
    targets[cap]={"conn":conn,"idx":idx,"srcnet":srcnet,"srcpad":[pp["x"],pp["y"]],"srcpin":pp["padNumber"]}
print("caps:",len(targets))
import collections
print(collections.Counter((v["conn"],v["srcnet"]) for v in targets.values()).most_common(5))
# geometry: conn centers x list, channel centers
order=sorted(old.keys(),key=lambda k:-old[k]["center"]["x"])
chanc={}
for a,b in zip(order,order[1:]): chanc[(a,b)]=(old[a]["center"]["x"]+old[b]["center"]["x"])/2
print("sample channel centers:",[round(v,1) for v in list(chanc.values())[:4]])
# Proposed: each conn's 2 caps go in the channel to its LEFT (smaller x, toward board left) except leftmost -> channel to its right.
# Cap y: north strip y in [-250,-50]? top pads end -673, board top 0 -> strip height ~600. Two caps side by side along x within channel.
# Channel width between pad columns ~372mil; cap dia 246 -> fits x-wise one per channel row; stack 2 caps vertically (y -80 and -380?) check pad clearance: top pad row y=-673.7, cap bbox half ~123 -> cap top at -380+123=-257 clear.
for cap,(conn,idx) in list(EXPLICIT.items())[:2]: print(cap,targets.get(cap))
json.dump({"targets":{k:v for k,v in targets.items()},"order":order},open(r".work_conn_20261213/plan/cap_targets_raw.json","w",encoding="utf-8"),ensure_ascii=False)
# print per-conn power pad coords summary for placement calc
for ds in order[:2]+order[-1:]:
    pp={int(p["padNumber"]):p for p in old[ds]["pads"]}
    print(ds,"ctrx",round(old[ds]["center"]["x"],1),"p5xy",round(pp[5]["x"],1),round(pp[5]["y"],1),"p9xy",round(pp[9]["x"],1),round(pp[9]["y"],1))
