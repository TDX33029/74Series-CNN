import json
d=json.load(open(r".work_conn_20261213/plan/drc_v21.json",encoding="utf-8"))
for v in (d.get("violations") or []):
    if v.get("name")!="Clearance Error": continue
    for sub in v.get("list") or []:
        for x in (sub.get("list") or []):
            if x.get("errorObjType") in ("Hole to Hole","Hole to TH Pad"):
                ed=(x.get("explanation") or {}).get("errData") or {}
                print(x.get("errorObjType"),"clearance=",ed.get("clearance"),"minDist=",ed.get("minDistance"))
                print("  param:",x.get("param"))
                print("  s1:",ed.get("obj1Suffix")," s2:",ed.get("obj2Suffix"))
                print()
                break
        else: continue
        break
    break
# count Hole-to-Hole same-net vs diff-net in v21
same=diff=0
for v in (d.get("violations") or []):
    if v.get("name")!="Clearance Error": continue
    for sub in v.get("list") or []:
        for x in (sub.get("list") or []):
            if x.get("errorObjType")!="Hole to Hole": continue
            ed=(x.get("explanation") or {}).get("errData") or {}
            def netof(s):
                s=s or ""
                return s[1:s.index(")")] if s.startswith("(") and ")" in s else s
            if netof(ed.get("obj1Suffix"))==netof(ed.get("obj2Suffix")): same+=1
            else: diff+=1
print("Hole-to-Hole same-net:",same,"diff-net:",diff)
