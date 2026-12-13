import json,math
plan=json.load(open(r".work_conn_20261213/plan/plan_final_v22.json",encoding="utf-8"))
def seg_pt(x1,y1,x2,y2,px,py):
    dx,dy=x2-x1,y2-y1; L2=dx*dx+dy*dy
    if L2==0: return math.hypot(px-x1,py-y1)
    t=max(0,min(1,((px-x1)*dx+(py-y1)*dy)/L2)); return math.hypot(px-(x1+t*dx),py-(y1+t*dy))
TN='/B04_S07_CONV1/C1_B0_1'; VN='/B04_S07_CONV1/C1_B0_3'
by={e["net"]:e for e in plan}
print("track net segs:")
for ln in by[TN]["lines"]: print(" ",ln)
print("track vias:",by[TN]["vias"])
print("via net segs:")
for ln in by[VN]["lines"]: print(" ",ln)
print("via net vias:",by[VN]["vias"])
# find all pairs with dist<25 for this track net
for vx,vy in by[VN]["vias"]:
    for ln in by[TN]["lines"]:
        cd=seg_pt(ln["X1"],ln["Y1"],ln["X2"],ln["Y2"],vx,vy)
        if cd<30: print("PAIR via",(vx,vy),"seg",ln,"dist",round(cd,2))
