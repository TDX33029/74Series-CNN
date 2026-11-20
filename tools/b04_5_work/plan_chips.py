import sys, json, math
sys.path.insert(0,r'D:/Document/tempPrj/74Series-CNN/tools/b04_5_work')
import layout_model as L

COLS=[
 (425,  ['U7001','U7017','U7140','U7142']),
 (827,  ['U7002','U7134','U7135']),
 (1381, ['U7132','U7133']),
 (1935, ['U7136','U7137','U7138']),
 (2333, ['U7148','U7145','U7022']),
 (2735, ['U7139','U7019','U7141','U7143']),
 (3148, ['U7111','U14012','U14013','U7144']),
]
OFFS=[0,40,20,60,30,10,50]   # downward stagger (mil)

def col_plan(x, dl, off):
    y=None; prev=None; out=[]
    for d in dl:
        c=L.yc(d)
        if y is None: y = -(c+55) - off
        else: y = y-(prev+c+85)
        out.append((d,x,y)); prev=c
    return out

plan={}
for (x,dl),off in zip(COLS,OFFS):
    for d,px,py in col_plan(x,dl,off): plan[d]=(px,py)

chips=sorted(plan)
allpads={d:L.pads_at(d,90,plan[d][0],plan[d][1]) for d in chips}

# min gaps
def minpair(A,B):
    m=1e9; arg=None
    for a in A:
        for b in B:
            g=L.pad_gap(a,b)
            if g<m: m=g; arg=(a,b)
    return m,arg

worst=[]
for i in range(len(chips)):
    for j in range(i+1,len(chips)):
        a,b=chips[i],chips[j]
        g,_=minpair(allpads[a],allpads[b])
        if g<60: worst.append((round(g,2),a,b))
for d in chips:
    g,_=minpair(allpads[d],L.HDR)
    worst.append((round(g,2),d,'HDR'))
worst.sort()
print("=== tightest chip-chip / chip-header gaps ===")
for w in worst[:25]: print(w)

print("\n=== board edge margins (pad edge to outline) ===")
for d in chips:
    x0,x1,y0,y1=L.bbox(allpads[d])
    m=min(x0, L.BW-x1, -y1, y0+L.BH)
    print(f"{d:7s} L={x0:7.2f} R={L.BW-x1:6.2f} T={-y1:6.2f} B={y0+L.BH:7.2f}")

print("\n=== column layout ===")
for (x,dl),off in zip(COLS,OFFS):
    print(f"-- x={x} off={off}")
    for d,px,py in col_plan(x,dl,off):
        x0,x1,y0,y1=L.bbox(allpads[d])
        print(f"   {d:7s} y={py:9.2f} padX[{x0:7.1f},{x1:7.1f}] padY[{y0:8.1f},{y1:8.1f}]")
print('\nmin gap overall', min(w[0] for w in worst))
json.dump({k:[round(v[0],3),round(v[1],3)] for k,v in plan.items()},
          open(r'D:/Document/tempPrj/74Series-CNN/tools/b04_5_work/chip_plan.json','w'), indent=1)
