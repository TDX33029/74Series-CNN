import json,sys,math,re
dump=json.load(open(sys.argv[1],encoding='utf-8'))
comps=[c for c in dump['comps'] if c.get('des')]
X0,Yt,W,H=0.0,0.0,3937.0079,3228.3465
X1=X0+W;Y0=-H;Y1=0.0
pads=[]
for c in comps:
    for p in c.get('pins',[]):
        pa=p.get('pad') or []
        r=max(pa[1],pa[2])/2 if len(pa)>=3 else 31.5
        pads.append((float(p['x']),float(p['y']),r,p.get('net') or '',c['des'],c.get('layer'),p.get('n')))
print('SAME-LAYER GAP <6:')
v=[]
for i in range(len(pads)):
    x1,y1,r1,n1,d1,l1,pn1=pads[i]
    for j in range(i+1,len(pads)):
        x2,y2,r2,n2,d2,l2,pn2=pads[j]
        if d1==d2 or l1!=l2:continue
        if n1 and n2 and n1==n2:continue
        g=math.hypot(x1-x2,y1-y2)-r1-r2
        if g<6: v.append((g,d1,pn1,n1,x1,y1,d2,pn2,n2,x2,y2,l1))
for g in sorted(v):
    print('  gap=%.2f %s(pin%s n=%s @%.1f,%.1f) <-> %s(pin%s n=%s @%.1f,%.1f) L=%s'%g)
print('\nOUT OF BOUNDS:')
for x,y,r,net,des,lay,pn in pads:
    if des.startswith('J') and not des.startswith('LED'):continue
    if x-r<X0+11.8 or x+r>X1-11.8 or y-r<Y0+11.8 or y+r>Y1-11.8:
        print('  %s pin%s net=%s @(%.1f,%.1f) r=%.1f L=%s left=%.1f right=%.1f top=%.1f bot=%.1f'%(
            des,pn,net,x,y,r,lay,x-r,x+r,y+r,y-r))
