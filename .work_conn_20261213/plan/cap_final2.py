import json
old=json.load(open(r".work_conn_20261213/plan/pads_live.json",encoding="utf-8"))
live=json.load(open(r".work_conn_20261213/plan/pads_live2.json",encoding="utf-8"))
plan=json.load(open(r".work_conn_20261213/plan/cap_place.json",encoding="utf-8"))
# 1) C1 (user's +5V cap on J20001) missing from map -> add manually
pads={int(p["padNumber"]):p for p in old["J20001"]["pads"]}
plan["C1"]={"conn":"J20001","rail":"+5V","cx":12357,"cy":-200,"src":[pads[5]["x"],pads[5]["y"]],"srcpin":5}
# 2) duplicates for J20001: C200011(+5V)/C200012(+VLED) collide with C1/C2 -> move them to west strip of J20001 (channel J20001|J20101, x=11777) side-by-side x offsets
plan["C200011"].update({"cx":11650,"cy":-200})
plan["C200012"].update({"cx":11650,"cy":-460})
# 3) J20101's channel (west, ch between J20101,J20201 = ch1 center 11304.9) currently holds C21001/C21002 (user-named pilot) AND C201011? check designator list: no C201011 (numbering: J20101 caps are C21001/C21002 pilot names) - verify counts per conn below.
json.dump(plan,open(r".work_conn_20261213/plan/cap_place.json","w",encoding="utf-8"),ensure_ascii=False,indent=1)
import collections
cnt=collections.Counter((v["conn"],v["rail"]) for v in plan.values())
expect={(c,r) for c in old for r in ("+5V","+VLED")}
got=set(cnt.keys())
print("total caps:",len(plan))
print("missing (conn,rail):",sorted(expect-got))
print("duplicated:",{k:v for k,v in cnt.items() if v!=1})
# geometry re-check incl C1
allpads=[(p["x"],p["y"]) for ds in old for p in old[ds]["pads"]]
def collide(cx,cy,selfcap):
    for px,py in allpads:
        if abs(px-cx)<31.5+123+10 and abs(py-cy)<31.5+123+10: return (px,py)
    return None
bad=[(c,collide(v["cx"],v["cy"],c)) for c,v in plan.items() if collide(v["cx"],v["cy"],c)]
print("pad collisions:",bad)
# cap-cap pairs too close (<246+20)
bs=list(plan.items()); close=[]
for i in range(len(bs)):
    for j in range(i+1,len(bs)):
        (ca,va),(cb,vb)=bs[i],bs[j]
        if abs(va["cx"]-vb["cx"])<266 and abs(va["cy"]-vb["cy"])<266: close.append((ca,cb))
print("cap pairs too close:",close)
for c in ["C1","C2","C200011","C21001"]: print(c,plan[c])
