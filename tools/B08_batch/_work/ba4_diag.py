#!/usr/bin/env python3
import json,sys,math,re
dump=json.load(open(sys.argv[1],encoding='utf-8'))
comps=[c for c in dump['comps'] if c.get('des')]
for o in dump.get('outline',[]):
    poly=o.get('polygon')
    if poly and poly[0]=='R': outline=[float(x) for x in poly[1:]];break
X0,Yt,W,H=outline[0],outline[1],outline[2],outline[3]
X1=X0+W
uys=[float(c['y'])for c in comps if c['des'].startswith('U')]
sign=1 if(sum(1 for y in uys if y>0)>=sum(1 for y in uys if y<0))else -1
Y0,Y1=(-H,0.0)if sign==-1 else(0.0,H)
CLEAR=6.0;EDGE=11.8
pads=[]
for c in comps:
    for p in c.get('pins',[]):
        pa=p.get('pad') or [];r=max(pa[1],pa[2])/2 if len(pa)>=3 else 31.5
        pads.append((float(p['x']),float(p['y']),r,p.get('net') or '',c['des'],c.get('layer'),p.get('n')))
# out of bounds
print('=== OUT OF BOUNDS (pads) ===')
for x,y,r,net,des,lay,n in pads:
    if des.startswith('J') and not des.startswith('LED'):continue
    if x-r<X0+EDGE or x+r>X1-EDGE or y-r<Y0+EDGE or y+r>Y1-EDGE:
        print(f'  {des} pin{n} net={net} at ({x:.1f},{y:.1f}) r={r} xspan[{x-r:.1f},{x+r:.1f}] yspan[{y-r:.1f},{y+r:.1f}]')
# same layer clearance
print('=== SAME LAYER GAP < 10mil (details) ===')
res=[]
for i in range(len(pads)):
    x1,y1,r1,n1,d1,l1,_=pads[i]
    for j in range(i+1,len(pads)):
        x2,y2,r2,n2,d2,l2,_=pads[j]
        if d1==d2 or l1!=l2:continue
        if n1 and n2 and n1==n2:continue
        g=math.hypot(x1-x2,y1-y2)-r1-r2
        if g<10:res.append((g,d1,d2,n1,n2,x1,y1,x2,y2))
res.sort()
for g,d1,d2,n1,n2,x1,y1,x2,y2 in res:
    print(f'  {d1}<->{d2} gap={g:.2f} net[{n1}] vs [{n2}] p1=({x1:.1f},{y1:.1f}) p2=({x2:.1f},{y2:.1f})')
print('count<6:',sum(1 for g,*_ in res if g<6),' count<10:',len(res))
