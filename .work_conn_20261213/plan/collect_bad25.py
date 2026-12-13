import json,collections
d=json.load(open(r".work_conn_20261213/plan/drc_v25.json",encoding="utf-8"))
def items(name):
    for v in (d.get("violations") or []):
        if v.get("name")==name:
            out=[]
            for sub in v.get("list") or []: out+=sub.get("list") or []
            return out
    return []
clr=items("Clearance Error")
print("clearance:",len(clr),collections.Counter(x.get("errorObjType") for x in clr))
def netof(s):
    s=s or ""
    return s[1:s.index(")")] if s.startswith("(") and ")" in s else s
nets=set()
for x in clr:
    ed=(x.get("explanation") or {}).get("errData") or {}
    for k in ("obj1Suffix","obj2Suffix"):
        n=netof(ed.get(k) or "")
        if n and n not in ("GND","+5V","+VLED"): nets.add(n)
print("bad nets:",len(nets),sorted(nets))
json.dump(sorted(nets),open(r".work_conn_20261213/plan/bad25.json","w",encoding="utf-8"),ensure_ascii=False,indent=1)
