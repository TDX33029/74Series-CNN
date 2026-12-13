import json,copy
plan=json.load(open(r".work_conn_20261213/plan/plan_v18c.json",encoding="utf-8"))
by={e["net"]:e for e in plan}
vled=by["+VLED"]; gnd=by["GND"]
seg=vled["lines"][9]
print("before:",seg)
# neighbor context
for i in range(max(0,9-3), min(len(vled["lines"]),9+4)):
    print(i, vled["lines"][i])
print("vias near:", [v for v in vled["vias"] if abs(v[0]-12137.5)<300 and abs(v[1]+3662.5)<300])
print("GND lines near via:")
for i,ln in enumerate(gnd["lines"]):
    if min(max(ln["X1"],ln["X2"]),12137.5)>=min(ln["X1"],ln["X2"])-50 and max(ln["X1"],ln["X2"])>=12137.5-50 and min(max(ln["Y1"],ln["Y2"]),-3662.5)>=min(ln["Y1"],ln["Y2"])-50 and max(ln["Y1"],ln["Y2"])>=-3662.5-50:
        # crude: endpoint near
        if any(abs(x-12137.5)<200 and abs(y+3662.5)<200 for x,y in [(ln["X1"],ln["Y1"]),(ln["X2"],ln["Y2"])]):
            print(i,ln)
