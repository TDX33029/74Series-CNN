import json,collections
d=json.load(open(r".work_conn_20261213/plan/drc_final.json",encoding="utf-8"))
def items(name):
    for v in (d.get("violations") or []):
        if v.get("name")==name:
            out=[]
            for sub in v.get("list") or []: out+=sub.get("list") or []
            return out
    return []
for x in items("Clearance Error"):
    ed=(x.get("explanation") or {}).get("errData") or {}
    print(x.get("errorObjType"),"shouldBe=",(x.get("param") or {}).get("shouldBe"),"minDist=",ed.get("minDistance"),"clearance=",ed.get("clearance"),"s1=",ed.get("obj1Suffix"),"s2=",ed.get("obj2Suffix"))
