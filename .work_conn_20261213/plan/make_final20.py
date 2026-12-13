import json
plan=json.load(open(r".work_conn_20261213/plan/plan_final_v20.json",encoding="utf-8"))
DROP={'/B04_S07_CONV1/C1_A1_5','/B12_S10_TOP_IO/NOT_LOAD_EN'}
for e in plan:
    if e["net"] in DROP:
        e["lines"]=[]; e["vias"]=[]; e["failed"]=True
json.dump(plan,open(r".work_conn_20261213/plan/plan_final_v21.json","w",encoding="utf-8"))
sig=[e for e in plan if e["net"] not in ("GND","+5V","+VLED")]
print("signal routed:",sum(1 for e in sig if not e["failed"]),"failed:",sum(1 for e in sig if e["failed"]),"segs:",sum(len(e['lines']) for e in sig),"vias:",sum(len(e['vias']) for e in sig))
failed=sorted(e["net"] for e in sig if e["failed"])
json.dump(failed,open(r".work_conn_20261213/plan/failed_final_v21.json","w",encoding="utf-8"),ensure_ascii=False,indent=1)
print("failed count:",len(failed))
