import json,math
plan=json.load(open(r".work_conn_20261213/plan/plan_v18c.json",encoding="utf-8"))
by={e["net"]:e for e in plan}
def seg_pt(x1,y1,x2,y2,px,py):
    dx,dy=x2-x1,y2-y1; L2=dx*dx+dy*dy
    if L2==0: return math.hypot(px-x1,py-y1)
    t=max(0,min(1,((px-x1)*dx+(py-y1)*dy)/L2)); return math.hypot(px-(x1+t*dx),py-(y1+t*dy))
gnd=by["GND"]; vled=by["+VLED"]
print("GND vias",len(gnd["vias"]),"lines",len(gnd["lines"]))
print("+VLED vias",len(vled["vias"]),"lines",len(vled["lines"]))
for i,ln in enumerate(vled["lines"]):
    half=vled["width"]/2
    for vx,vy in gnd["vias"]:
        cd=seg_pt(ln["X1"],ln["Y1"],ln["X2"],ln["Y2"],vx,vy)
        gap=cd-7-half
        hole=cd-6-half
        if gap<8 or hole<8:
            print(f"VLED seg[{i}] L{ln['Layer']} ({ln['X1']},{ln['Y1']})->({ln['X2']},{ln['Y2']}) w={vled['width']} vs GND via ({vx},{vy}) center={cd:.2f} gap14={gap:.2f} holegap={hole:.2f}")
# also GND segs vs VLED vias symmetrical (same pairs) and VLED via vs GND seg
for i,ln in enumerate(gnd["lines"]):
    half=gnd["width"]/2
    for vx,vy in vled["vias"]:
        cd=seg_pt(ln["X1"],ln["Y1"],ln["X2"],ln["Y2"],vx,vy)
        gap=cd-7-half
        if gap<6.0:
            print(f"GND seg[{i}] vs VLED via ({vx},{vy}) center={cd:.2f} gap={gap:.2f}")
