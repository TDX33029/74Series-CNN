import json
plan=json.load(open(r".work_conn_20261213/plan/plan_v18c.json",encoding="utf-8"))
# v18c signal nets are fully compliant (chk14 errs only in +VLED/GND pair). Drop power rails from track plan:
# they will be handled as pour / user power, same as sub-board F1 practice. Keep entries marked failed so counts include them.
for e in plan:
    if e["net"] in ("GND","+5V","+VLED"):
        e["lines"]=[]; e["vias"]=[]; e["failed"]=True
json.dump(plan,open(r".work_conn_20261213/plan/plan_final_v18.json","w",encoding="utf-8"))
sig=[e for e in plan if e["net"] not in ("GND","+5V","+VLED")]
print("signal routed:",sum(1 for e in sig if not e["failed"]),"failed:",sum(1 for e in sig if e["failed"]),"segs:",sum(len(e['lines']) for e in sig),"vias:",sum(len(e['vias']) for e in sig))
failed=sorted(e["net"] for e in sig if e["failed"])
json.dump(failed,open(r".work_conn_20261213/plan/failed_final_v18.json","w",encoding="utf-8"),ensure_ascii=False,indent=1)
print(failed[:20])
