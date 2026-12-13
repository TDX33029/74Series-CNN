import json,math,collections
plan=json.load(open(r".work_conn_20261213/plan/plan_v3.json",encoding="utf-8"))
def seg_pt(x1,y1,x2,y2,px,py):
    dx,dy=x2-x1,y2-y1; L2=dx*dx+dy*dy
    if L2==0: return math.hypot(px-x1,py-y1)
    t=max(0,min(1,((px-x1)*dx+(py-y1)*dy)/L2)); return math.hypot(px-(x1+t*dx),py-(y1+t*dy))
def seg_seg(a,b,c,d): return min(seg_pt(c[0],c[1],d[0],d[1],a[0],a[1]),seg_pt(c[0],c[1],d[0],d[1],b[0],b[1]),seg_pt(a[0],a[1],b[0],b[1],c[0],c[1]),seg_pt(a[0],a[1],b[0],b[1],d[0],d[1]))
bylayer=collections.defaultdict(list)
for e in plan:
    if e["failed"]: continue
    for ln in e["lines"]: bylayer[ln["Layer"]].append((e["net"],ln))
for lay in sorted(bylayer):
    lst=bylayer[lay]; hits=[]
    for i,(n1,l1) in enumerate(lst):
        for n2,l2 in lst[i+1:]:
            if n1==n2: continue
            if max(l1["X1"],l1["X2"])<min(l2["X1"],l2["X2"])-80 or max(l2["X1"],l2["X2"])<min(l1["X1"],l1["X2"])-80 or max(l1["Y1"],l1["Y2"])<min(l2["Y1"],l2["Y2"])-80 or max(l2["Y1"],l2["Y2"])<min(l1["Y1"],l1["Y2"])-80: continue
            d=seg_seg((l1["X1"],l1["Y1"]),(l1["X2"],l1["Y2"]),(l2["X1"],l2["Y1"]),(l2["X2"],l2["Y2"]))
            if d<16: hits.append((round(d,1),n1,n2,l1,l2))
    print(f"L{lay} close pairs(<16):",len(hits))
    for h in hits[:6]: print("  ",h)
