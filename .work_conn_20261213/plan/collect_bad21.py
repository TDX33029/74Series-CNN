import json,collections
d=json.load(open(r".work_conn_20261213/plan/drc_v21.json",encoding="utf-8"))
def items(name):
    for v in (d.get("violations") or []):
        if v.get("name")==name:
            out=[]
            for sub in v.get("list") or []: out+=sub.get("list") or []
            return out
    return []
clr=items("Clearance Error")
print("clearance:",len(clr))
cats=collections.Counter(x.get("errorObjType") for x in clr)
print(dict(cats))
nets=set()
def netof(s):
    if not s: return ""
    s=s.strip()
    if s.startswith("(") and ")" in s: return s[1:s.index(")")]
    return s
for x in clr:
    ed=(x.get("explanation") or {}).get("errData") or {}
    for k in ("obj1Suffix","obj2Suffix"):
        n=netof(ed.get(k) or "")
        if n and n not in ("GND","+5V","+VLED"): nets.add(n)
print("bad nets:",len(nets))
json.dump(sorted(nets),open(r".work_conn_20261213/plan/bad21.json","w",encoding="utf-8"),ensure_ascii=False,indent=1)
print(sorted(nets)[:20])
# show non-track-via categories fully
for x in clr:
    if x.get("errorObjType")!="Track to Via":
        ed=(x.get("explanation") or {}).get("errData") or {}
        print(x.get("errorObjType"),ed.get("minDistance"),ed.get("obj1Suffix"),"||",ed.get("obj2Suffix"))
