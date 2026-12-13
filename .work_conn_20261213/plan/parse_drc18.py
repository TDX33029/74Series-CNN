import json,collections
d=json.load(open(r".work_conn_20261213/plan/drc_final.json",encoding="utf-8"))
viol=d.get("violations") or []
for v in viol:
    print("==",v.get("name"),"count:",v.get("count"))
    lst=v.get("list") or []
    if lst:
        print("sample keys:",list(lst[0].keys()))
        print(json.dumps(lst[0],ensure_ascii=False)[:1500])
    c=collections.Counter()
    nets=collections.Counter()
    for sub in lst:
        c[(str(sub.get("errorObjType")),str(sub.get("obj1Type")),str(sub.get("obj2Type")))]+=1
        nets[str(sub.get("net"))]+=1
    for k,n in c.most_common(12): print("  ",k,n)
    print("  top nets:",nets.most_common(8))
print("binding:",json.dumps(d.get("binding"),ensure_ascii=False)[:600])
