import json,math,sys
pf=sys.argv[1]; out=sys.argv[2]
plan=json.load(open(pf,encoding="utf-8"))
def chamfer_entry(e):
    L=e["lines"]
    if not L: return L,0
    # build per-layer continuous chains by endpoint matching within entry (order preserved)
    out=[]; fixed=0; i=0
    # process sequentially: when seg k and k+1 share endpoint+layer with 90deg, chamfer if both legs >=12.5mil long enough (they are >=25)
    res=list(L)
    # iterative single pass with rebuild chain points per contiguous chain
    # simpler: walk segments, maintain current polyline points
    chains=[]; cur=[res[0]]; 
    for ln in res[1:]:
        prev=cur[-1]
        if prev["Layer"]==ln["Layer"] and prev["X2"]==ln["X1"] and prev["Y2"]==ln["Y1"]:
            cur.append(ln)
        else:
            chains.append(cur); cur=[ln]
    chains.append(cur)
    new=[]
    for ch in chains:
        # points
        pts=[(ch[0]["X1"],ch[0]["Y1"])]+[(s["X2"],s["Y2"]) for s in ch]
        lay=ch[0]["Layer"]
        # chamfer each interior vertex with 90deg if legs >= 25 (one cell) -- shorten by min(25, leg/2)? use 25 if leg>=50 else 12.5? legs here are multiples of 25; use cut=min(25, leg1-1, leg2-1) need >=12.5 leftover each side... require leg>=37.5 for cut25 else cut=leg/2
        verts=[pts[0]]
        for k in range(1,len(pts)-1):
            a,b,c=pts[k-1],pts[k],pts[k+1]
            v1=(b[0]-a[0],b[1]-a[1]); v2=(c[0]-b[0],c[1]-b[1])
            l1=math.hypot(*v1); l2=math.hypot(*v2)
            dot=v1[0]*v2[0]+v1[1]*v2[1]
            if l1 and l2 and abs(dot/(l1*l2))<0.01:
                ax1=(v1[0]==0 or v1[1]==0); ax2=(v2[0]==0 or v2[1]==0)
                if ax1 and ax2:
                    cut=(25.0 if (l1>=50 and l2>=50) else (12.5 if (l1>=25 and l2>=25) else min(l1,l2)/2))
                    u1=(v1[0]/l1,v1[1]/l1); u2=(v2[0]/l2,v2[1]/l2)
                    p1=(b[0]-u1[0]*cut,b[1]-u1[1]*cut); p2=(b[0]+u2[0]*cut,b[1]+u2[1]*cut)
                    verts.append(p1); verts.append(p2); fixed+=1; continue
                elif (not ax1) and (not ax2) and l1>=70 and l2>=70:
                    cutlen=35.35533905932738
                    u1=(v1[0]/l1,v1[1]/l1); u2=(v2[0]/l2,v2[1]/l2)
                    p1=(b[0]-u1[0]*cutlen,b[1]-u1[1]*cutlen); p2=(b[0]+u2[0]*cutlen,b[1]+u2[1]*cutlen)
                    verts.append(p1); verts.append(p2); fixed+=1; continue
            verts.append(b)
        verts.append(pts[-1])
        for a,b in zip(verts,verts[1:]):
            if a!=b: new.append({"Layer":lay,"X1":a[0],"Y1":a[1],"X2":b[0],"Y2":b[1]})
    return new,fixed
tot=0
for e in plan:
    if e["failed"]: continue
    nl,f=chamfer_entry(e)
    e["lines"]=nl; tot+=f
json.dump(plan,open(out,"w",encoding="utf-8"))
print("chamfered joints:",tot,"->",out)
