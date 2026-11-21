import json,sys,math,re
sys.path.insert(0,'tools/layout_tools')
dump=json.load(open(sys.argv[1],encoding='utf-8'))
comps=[c for c in dump['comps'] if c.get('des')]
outline=None
for o in dump.get('outline',[]):
    poly=o.get('polygon')
    if poly and poly[0]=='R': outline=[float(x) for x in poly[1:]];break
X0,Yt,W,H=outline[0],outline[1],outline[2],outline[3]
Y0,Y1=-H,0.0
X1=X0+W
pads=[]
for c in comps:
    for p in c.get('pins',[]):
        pa=p.get('pad') or []
        r=max(pa[1],pa[2])/2 if len(pa)>=3 else 31.5
        pads.append((float(p['x']),float(p['y']),r,p.get('net') or '',c['des'],c.get('layer')))
# over edge
print('EDGE violations:')
for x,y,r,net,des,lay in pads:
    if des.startswith('J') and not des.startswith('LED'):continue
    if x-r<X0+11.8 or x+r>X1-11.8 or y-r<Y0+11.8 or y+r>Y1-11.8:
        print('  ',des,'x=%.1f y=%.1f r=%.1f net=%s'%(x,y,r,net))
# body overlap
def fpLW(fp):
    m=re.search(r'L([\d.]+)-W([\d.]+)',fp or '')
    return (float(m.group(1))*1000/25.4,float(m.group(2))*1000/25.4) if m else (None,None)
bmap={}
for c in comps:
    L,Wd=fpLW(c.get('fp'))
    if not L:continue
    rot=abs(c.get('rot',0))%180; w,h=(Wd,L) if rot==90 else (L,Wd)
    x,y=float(c['x']),float(c['y'])
    bmap[c['des']]=(x-w/2,y-h/2,x+w/2,y+h/2,c.get('layer'))
ds=list(bmap)
print('BODY overlap:')
for i in range(len(ds)):
    for j in range(i+1,len(ds)):
        a,b=bmap[ds[i]],bmap[ds[j]]
        if a[4]!=b[4]:continue
        ox=min(a[2],b[2])-max(a[0],b[0]); oy=min(a[3],b[3])-max(a[1],b[1])
        if ox>0 and oy>0 and ox*oy>4:
            print('  ',ds[i],'<->',ds[j],'overlap=%.1fx%.1f'%(ox,oy))
