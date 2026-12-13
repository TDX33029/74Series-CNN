import json,math,collections
plan=json.load(open(r".work_conn_20261213/plan/plan_final_v23.json",encoding="utf-8"))
c=json.load(open(r".work_conn_20261213/plan/plan_final_v23.json.chk21.json",encoding="utf-8"))
bad=set(c["bad"])
live=json.load(open(r".work_conn_20261213/plan/pads_new_layout.json",encoding="utf-8"))
padbynet=collections.defaultdict(list)
for ds,info in live.items():
    for p in info["pads"]: padbynet[p.get("net") or ""].append((ds,p["x"],p["y"]))
# drop bad nets entirely (conservative, F2 manual list)
for e in plan:
    if e["net"] in bad:
        e["lines"]=[]; e["vias"]=[]; e["failed"]=True
json.dump(plan,open(r".work_conn_20261213/plan/plan_final_v23b.json","w",encoding="utf-8"))
sig=[e for e in plan if e["net"] not in ("GND","+5V","+VLED")]
print("signal routed:",sum(1 for e in sig if not e["failed"]),"failed:",sum(1 for e in sig if e["failed"]),"segs:",sum(len(e['lines']) for e in sig),"vias:",sum(len(e['vias']) for e in sig))
failed=sorted(e["net"] for e in sig if e["failed"])
json.dump(failed,open(r".work_conn_20261213/plan/failed_final_v23.json","w",encoding="utf-8"),ensure_ascii=False,indent=1)
print("dropped:",len(bad))
