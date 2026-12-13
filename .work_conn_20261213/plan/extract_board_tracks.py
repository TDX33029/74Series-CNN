import subprocess,os,json,collections,math,sys
WIN="b2f658ce-797f-49e6-af4a-6c450feee4b4"; PCB="d37f0e53933ec064"
env=dict(os.environ); env["MSYS_NO_PATHCONV"]="1"
p=subprocess.run(["easyeda","pcb","track-list","--doc",PCB,"--window",WIN],capture_output=True,text=True,encoding="utf-8",errors="replace",timeout=600,env=env)
d=json.loads(p.stdout); r=d.get("result") or d
lines=r.get("lines") or []
print("board tracks:",len(lines))
by=collections.defaultdict(list)
for t in lines: by[t.get("net") or ""].append(t)
plan=json.load(open(r".work_conn_20261213/plan/plan_v15_sub.json",encoding="utf-8"))
# angle check on board geometry: group consecutive by net+layer chain order as listed (track-list order)
tot=0; right=0; bad=0
for net,ts in by.items():
    # sort each layer chain by connectivity greedy
    for t in ts:
        tot+=1
        dx,dy=t["endX"]-t["startX"],t["endY"]-t["startY"]
        if not (abs(dy)<0.01 or abs(dx)<0.01 or abs(abs(dx)-abs(dy))<0.01): bad+=1
    # joints: build map start->track per layer
    for lay in set(t["layer"] for t in ts):
        lt=[t for t in ts if t["layer"]==lay]
        starts={(round(t["startX"],2),round(t["startY"],2)):t for t in lt}
        for t in lt:
            nxt=starts.get((round(t["endX"],2),round(t["endY"],2)))
            if nxt:
                v1=(t["endX"]-t["startX"],t["endY"]-t["startY"]); v2=(nxt["endX"]-nxt["startX"],nxt["endY"]-nxt["startY"])
                l1=math.hypot(*v1); l2=math.hypot(*v2)
                if l1 and l2 and abs((v1[0]*v2[0]+v1[1]*v2[1])/(l1*l2))<0.01: right+=1
print("board segs:",tot,"non-HV45:",bad,"90deg joints:",right)
# sample conflicting pair geometry: MADDR13 track e7702 vs MADDR15 via e902 (pos x1140.2,y-334.8 x10 => 11402,-3348)
live=json.load(open(r".work_conn_20261213/plan/pads_new_layout.json",encoding="utf-8"))
# find plan segs/vias near (11402,-3348)
for e in plan:
    if e["net"] in ("/B03_S04_MEMORIES/MADDR13","/B03_S04_MEMORIES/MADDR15"):
        print(e["net"],"vias near:",[v for v in e["vias"] if abs(v[0]-11402)<300 and abs(v[1]+3348)<300])
        for ln in e["lines"]:
            if min(ln["X1"],ln["X2"])<11700 and max(ln["X1"],ln["X2"])>11100 and min(ln["Y1"],ln["Y2"])<-3600 and max(ln["Y1"],ln["Y2"])>-3100:
                print(" ",ln)
