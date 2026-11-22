import json, math, collections, sys
path = sys.argv[1] if len(sys.argv)>1 else "tools/route_b01/work/B01_cur6.json"
d=json.load(open(path))
my_nets={"$1N2388","DONE","ERROR","RESULT_VALID","START",
 "/B01_S01_SUPERVISOR/RESULT_VALID_CLEAR_N","/B01_S01_SUPERVISOR/TC11",
 "/B01_S01_SUPERVISOR/TC4","/B01_S01_SUPERVISOR/TC_CARRY3"}
groups=collections.defaultdict(list)
for t in d["copper"]["lines"]:
    if t.get("net") not in my_nets: continue
    dx=t["endX"]-t["startX"]; dy=t["endY"]-t["startY"]
    ok = abs(dx)<0.01 or abs(dy)<0.01 or abs(abs(dx)-abs(dy))<0.5
    if not ok:
        ang=math.degrees(math.atan2(dy,dx))%180
        groups[t["net"]].append((t["primitiveId"],t["layer"],round(t["startX"],1),round(t["startY"],1),round(t["endX"],1),round(t["endY"],1),round(ang,1)))
for net,g in groups.items():
    print("NET",net,"non-45/90 segments:",len(g))
    for r in g[:40]: print("   ",r)
print("TOTAL",sum(len(g) for g in groups.values()))
